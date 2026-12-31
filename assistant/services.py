"""AI assistant with a configurable OpenAI-compatible provider and local fallback."""
import ast
import json
import logging
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.db.models import Count
from django.utils import timezone

logger = logging.getLogger(__name__)


class AIError(Exception):
    pass


def is_configured() -> bool:
    return bool(settings.AI_API_KEY)


def _call_ai(system_prompt: str, user_prompt: str) -> str:
    if not is_configured():
        raise AIError("AI provider is not configured.")
    payload = {
        "model": settings.AI_MODEL,
        "temperature": 0.2,
        "max_tokens": 900,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    request = Request(
        f"{settings.AI_API_BASE_URL}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {settings.AI_API_KEY}"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=settings.AI_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 401:
            raise AIError("The AI provider rejected the configured API key.") from exc
        if exc.code == 429:
            raise AIError("The AI provider rate limit was reached. Try again shortly.") from exc
        raise AIError(f"The AI provider returned an error ({exc.code}).") from exc
    except (URLError, TimeoutError, OSError) as exc:
        logger.warning("AI provider request failed: %s", exc)
        raise AIError("Could not reach the AI provider. Check your network connection.") from exc
    except (ValueError, json.JSONDecodeError) as exc:
        raise AIError("The AI provider returned an unreadable response.") from exc
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIError("The AI provider response did not contain a message.") from exc
    text = (content or "").strip()
    if not text:
        raise AIError("The AI provider returned an empty response.")
    return text[:8000]


SYSTEM_PROMPTS = {
    "explain": "You are a senior software engineer mentoring a developer. Explain the code clearly: purpose, walkthrough, important edge cases, and one or two concrete improvements. Be concise and use short headings.",
    "task_description": "You are a project manager writing a practical engineering task description. Return: Summary, Acceptance criteria (checkbox bullets), Technical notes, and Suggested test cases. Do not invent requirements not implied by the input.",
    "debug": "You are a debugging partner. Give an ordered, concrete troubleshooting plan, likely causes ranked by probability, what to log or inspect at each step, and a minimal verification test.",
    "summarize_project": "You are a delivery lead. Summarize the project's status in at most 180 words using only the supplied facts: progress, risks, blockers, and suggested next actions.",
}


def _python_analysis(code: str) -> str:
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"Python syntax could not be parsed (line {exc.lineno or '?'}): {exc.msg}. Fix this syntax issue before running the code."
    imports, classes, functions = [], [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append(node.module or "")
        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
    parts = []
    if imports:
        parts.append("Imports: " + ", ".join(sorted(set(filter(None, imports)))[:15]))
    if classes:
        parts.append("Classes: " + ", ".join(sorted(set(classes))[:15]))
    if functions:
        parts.append("Functions: " + ", ".join(sorted(set(functions))[:25]))
    return "\n".join(parts) or "No functions, classes, or imports found — the snippet looks like top-level statements."


def _fallback_explain(code: str, language: str, topic: str) -> str:
    lines = [line for line in code.splitlines() if line.strip()]
    lines_of_code = len(lines)
    parts = [
        "Local analysis (AI provider not configured)",
        "=" * 42,
        f"Language: {language or 'unspecified'} · {lines_of_code} non-empty lines · {len(code)} characters.",
    ]
    if code.strip():
        normalized = language.lower()
        if normalized in ("python", "django") or (not language and ("def " in code or "import " in code)):
            parts.append("\n" + _python_analysis(code))
        elif normalized == "sql":
            upper = code.upper()
            kinds = [kind for kind in ("SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "JOIN", "GROUP BY", "ORDER BY") if re.search(rf"\b{kind}\b", upper)]
            parts.append("SQL operations detected: " + (", ".join(kinds) or "unknown statement"))
            if "SELECT *" in upper:
                parts.append("TIP: Replace SELECT * with explicit columns so result shape stays stable.")
        elif normalized in ("javascript", "html", "css"):
            parts.append("Markup/script structure: " + f"{code.count('<')} tag openers, {code.count('{')} brace blocks.")
        else:
            parts.append("No language-specific parser is available for this snippet.")
        signals = []
        for pattern, note in [
            (r"\beval\s*\(", "Dynamic eval/exec call — only use with trusted input."),
            (r"\bexec\s*\(", "Dynamic exec call — only use with trusted input."),
            (r"\bTODO\b|\bFIXME\b", "Contains TODO/FIXME markers worth turning into issues."),
            (r"except\s*:", "Bare except catches KeyboardInterrupt/SystemExit — catch specific exceptions."),
            (r"password\s*=\s*['\"][^'\"]+['\"]", "Possible hard-coded credential — move secrets to environment variables."),
            (r"innerHTML\s*=", "innerHTML assignment — sanitize untrusted input or use textContent."),
        ]:
            if re.search(pattern, code, flags=re.IGNORECASE):
                signals.append(note)
        if signals:
            parts.append("\nReview notes:\n" + "\n".join(f"- {note}" for note in signals))
    else:
        parts.append("\nPaste a snippet in the editor to receive structural analysis. Set AI_API_KEY to get a full natural-language explanation.")
    if topic.strip():
        parts.append(f"\nQuestion noted: {topic.strip()[:200]}")
    parts.append("\nNext step: configure AI_API_KEY (and optionally AI_MODEL / AI_API_BASE_URL) to enable the hosted explanation.")
    return "\n".join(parts)


def _fallback_task_description(title: str, project) -> str:
    title = title.strip() or "New development task"
    project_line = f"Project: {project.title}" if project else "Project: not specified"
    return (
        f"Summary\nImplement “{title}”.\n{project_line}\n\n"
        "Acceptance criteria\n"
        f"- [ ] “{title}” works for the primary happy path end to end\n"
        "- [ ] Input is validated and invalid input shows a helpful error\n"
        "- [ ] Permission checks prevent unauthorized users from viewing or changing the data\n"
        "- [ ] Loading, empty, and error states are handled in the UI (if applicable)\n"
        "- [ ] Automated tests cover success, permission denied, and malformed input\n\n"
        "Technical notes\n- Follow the existing project structure and naming.\n- Make the smallest change that satisfies the criteria.\n"
        "- Update documentation only where behaviour or setup changes.\n\n"
        "Suggested test cases\n- Happy path succeeds and persists the expected result.\n- Invalid or missing fields are rejected without a server error.\n"
        "- An unrelated user cannot access or modify the resource.\n\n"
        "(Generated by the local template because no AI provider is configured.)"
    )


def _fallback_debug(topic: str, language: str) -> str:
    topic = topic.strip() or "the issue"
    steps = [
        f"1. Reproduce {topic} reliably and write down the exact input, expected result, and actual result.",
        "2. Capture the full error message and stack trace; identify the first line that belongs to your code.",
        "3. Form one hypothesis at a time and inspect the state (values, database rows, HTTP response) right before the failure.",
        "4. Add a focused automated test that fails for the same reason, then make it pass with the smallest fix.",
        "5. Check boundary conditions: empty input, missing permissions, wrong types, duplicate submissions, and timeouts.",
        "6. Re-run the broader test suite and review the diff for unintended side effects.",
    ]
    hints = {
        "python": ["Check for None values, mutable default arguments, and exception handling that swallows errors.", "Run the failing function in isolation with Python's debugger or a small pytest test."],
        "django": ["Inspect Django's server log and the `django.request` logger; check URL patterns, migrations, and template context.", "Use `manage.py shell` or Django Debug Toolbar to inspect queries and permissions."],
        "javascript": ["Inspect the browser console and Network tab; confirm the request payload and response status.", "Check for race conditions around async/await and DOM readiness."],
        "sql": ["Run EXPLAIN on the query, check join conditions, and verify indexes on filter columns.", "Look for NULL comparisons, missing GROUP BY columns, and accidental many-to-many joins."],
    }
    extra = hints.get(language.lower(), [])
    body = "Local troubleshooting checklist (AI provider not configured)\n" + "=" * 54 + "\n" + "\n".join(steps)
    if extra:
        body += f"\n\n{language.title()} hints:\n" + "\n".join(f"- {hint}" for hint in extra)
    return body


def _project_facts(project) -> str:
    tasks = list(project.tasks.all())
    total = len(tasks)
    counts = {key: sum(1 for t in tasks if t.status == key) for key in ["todo", "in_progress", "review", "done"]}
    today = timezone.localdate()
    overdue = sum(1 for t in tasks if t.due_date and t.due_date < today and t.status != "done")
    members = project.memberships.count() + 1
    recent = list(project.activities.values_list("description", flat=True)[:5])
    lines = [
        f"Project: {project.title}",
        f"Status: {project.get_status_display()} · Priority: {project.get_priority_display()}",
        f"Progress: {project.progress}% · Deadline: {project.deadline or 'not set'}",
        f"Tasks: {total} total — {counts['todo']} to do, {counts['in_progress']} in progress, {counts['review']} in review, {counts['done']} done, {overdue} overdue",
        f"Team members with access: {members}",
    ]
    if recent:
        lines.append("Recent activity:\n" + "\n".join(f"- {item}" for item in recent))
    return "\n".join(lines)


def _fallback_summary(project) -> str:
    facts = _project_facts(project)
    tasks = list(project.tasks.all())
    total = len(tasks)
    done = sum(1 for t in tasks if t.status == "done")
    today = timezone.localdate()
    overdue = [t for t in tasks if t.due_date and t.due_date < today and t.status != "done"]
    active = sum(1 for t in tasks if t.status in ("in_progress", "review"))
    guidance = []
    if overdue:
        guidance.append(f"Prioritise {len(overdue)} overdue task(s), starting with the highest priority item.")
    if any(t.status == "review" for t in tasks):
        guidance.append("Review tasks waiting in Review to unblock completion.")
    if total == 0:
        guidance.append("Break the project scope into smaller tasks to start tracking progress.")
    elif done == total:
        guidance.append("All tasks are complete — verify acceptance criteria and close the project.")
    if not guidance:
        guidance.append("Keep working through the active task list and confirm the next milestone.")
    return "Project summary (computed locally — AI provider not configured)\n" + "=" * 58 + "\n" + facts + "\n\nNext actions:\n" + "\n".join(f"- {g}" for g in guidance)


def run_assistant(action: str, *, code: str = "", topic: str = "", language: str = "", project=None) -> dict:
    """Run the requested assistant action. Never raises for provider failures."""
    code = (code or "")[:12000]
    topic = (topic or "")[:500]
    if action == "explain":
        user_prompt = f"Language: {language or 'unknown'}\nOptional question: {topic or 'Explain this code.'}\n\nCode:\n```\n{code or '(no code supplied)'}\n```"
        fallback = lambda: _fallback_explain(code, language, topic)
    elif action == "task_description":
        user_prompt = f"Project: {project.title if project else 'unspecified'}\nTask title: {topic or 'New development task'}"
        fallback = lambda: _fallback_task_description(topic, project)
    elif action == "debug":
        user_prompt = f"Language/stack: {language or 'unspecified'}\nProblem: {topic or 'The application is not behaving as expected.'}\n\nRelevant code or error:\n```\n{code or '(none supplied)'}\n```"
        fallback = lambda: _fallback_debug(topic, language)
    elif action == "summarize_project":
        if project is None:
            return {"output": "Choose a project to summarize.", "source": "fallback", "notice": ""}
        user_prompt = "Summarize these project facts:\n" + _project_facts(project)
        fallback = lambda: _fallback_summary(project)
    else:
        return {"output": "Unknown assistant action.", "source": "fallback", "notice": ""}

    if not is_configured():
        return {"output": fallback(), "source": "fallback", "notice": "AI provider is not configured — showing a local result instead."}
    try:
        output = _call_ai(SYSTEM_PROMPTS[action], user_prompt)
        return {"output": output, "source": "ai", "notice": ""}
    except AIError as exc:
        logger.warning("AI assistant fallback used: %s", exc)
        return {"output": fallback(), "source": "fallback", "notice": f"{exc} Showing a local result instead."}
