"""GitHub OAuth and REST API client using only the standard library."""
import json
import logging
import secrets
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

logger = logging.getLogger(__name__)


class GitHubError(Exception):
    def __init__(self, message, status=None, rate_limited=False, retry_after=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.rate_limited = rate_limited
        self.retry_after = retry_after


def oauth_configured() -> bool:
    return bool(settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET)


def build_authorize_url(state: str) -> str:
    query = urlencode(
        {
            "client_id": settings.GITHUB_CLIENT_ID,
            "redirect_uri": settings.GITHUB_REDIRECT_URI,
            "scope": "read:user repo",
            "state": state,
            "allow_signup": "true",
        }
    )
    return f"https://github.com/login/oauth/authorize?{query}"


def new_state() -> str:
    return secrets.token_urlsafe(32)


def _http_error_message(exc: HTTPError, body: dict | None) -> GitHubError:
    retry_after = exc.headers.get("Retry-After") or exc.headers.get("X-RateLimit-Reset")
    remaining = exc.headers.get("X-RateLimit-Remaining")
    rate_limited = exc.code in (403, 429) and (remaining == "0" or exc.code == 429 or bool(retry_after))
    detail = ""
    if isinstance(body, dict):
        detail = body.get("message", "")
    if rate_limited:
        message = "GitHub rate limit reached. Wait a few minutes and try again."
    elif exc.code == 401:
        message = "GitHub authorization expired. Reconnect your account."
    elif exc.code == 404:
        message = "Repository not found or your GitHub account cannot access it."
    elif exc.code == 403:
        message = "GitHub denied access. Check the OAuth app's repository permissions."
    else:
        message = f"GitHub API error ({exc.code})."
    if detail and not rate_limited:
        message = f"{message} {detail[:160]}"
    return GitHubError(message, status=exc.code, rate_limited=rate_limited, retry_after=retry_after)


def _request(url, *, method="GET", token=None, data=None, headers=None):
    request_headers = {"Accept": "application/vnd.github+json", "User-Agent": "LemonCode/1.0"}
    if token:
        request_headers["Authorization"] = f"Bearer {token}"
    if headers:
        request_headers.update(headers)
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    request = Request(url, data=body, headers=request_headers, method=method)
    try:
        with urlopen(request, timeout=settings.GITHUB_TIMEOUT) as response:
            payload = response.read().decode("utf-8")
            return json.loads(payload) if payload else {}
    except HTTPError as exc:
        parsed = None
        try:
            parsed = json.loads(exc.read().decode("utf-8"))
        except Exception:
            pass
        raise _http_error_message(exc, parsed) from exc
    except (URLError, TimeoutError, OSError) as exc:
        logger.warning("GitHub request failed: %s", exc)
        raise GitHubError("Could not reach GitHub. Check your network connection and try again.") from exc
    except (ValueError, json.JSONDecodeError) as exc:
        raise GitHubError("GitHub returned an unexpected response.") from exc


def exchange_code_for_token(code: str) -> str:
    url = "https://github.com/login/oauth/access_token"
    payload = {
        "client_id": settings.GITHUB_CLIENT_ID,
        "client_secret": settings.GITHUB_CLIENT_SECRET,
        "code": code,
        "redirect_uri": settings.GITHUB_REDIRECT_URI,
    }
    result = _request(url, method="POST", data=payload, headers={"Accept": "application/json"})
    token = result.get("access_token") if isinstance(result, dict) else None
    if not token:
        error = result.get("error_description") or result.get("error") if isinstance(result, dict) else ""
        raise GitHubError(f"GitHub sign-in was not completed. {error}"[:220])
    return token


def get_authenticated_user(token: str) -> dict:
    return _request(f"{settings.GITHUB_API_URL}/user", token=token)


def list_user_repositories(token: str) -> list[dict]:
    query = urlencode({"sort": "updated", "per_page": 100, "affiliation": "owner,collaborator,organization_member"})
    result = _request(f"{settings.GITHUB_API_URL}/user/repos?{query}", token=token)
    if not isinstance(result, list):
        raise GitHubError("GitHub returned an unexpected repository list.")
    return result


def get_repository(token: str, full_name: str) -> dict:
    if not full_name or full_name.count("/") != 1 or not all(part.replace("-", "").replace("_", "").replace(".", "").isalnum() for part in full_name.split("/")):
        raise GitHubError("Invalid GitHub repository name.", status=400)
    return _request(f"{settings.GITHUB_API_URL}/repos/{full_name}", token=token)


def _short_commits(commits):
    if not isinstance(commits, list):
        return []
    result = []
    for item in commits[:8]:
        commit = item.get("commit", {})
        author = commit.get("author", {})
        result.append(
            {
                "sha": (item.get("sha") or "")[:7],
                "message": (commit.get("message") or "").split("\n", 1)[0][:180],
                "author": (item.get("author") or {}).get("login") or author.get("name") or "Unknown",
                "date": author.get("date", ""),
                "url": item.get("html_url", ""),
            }
        )
    return result


def _short_branches(branches):
    if not isinstance(branches, list):
        return []
    return [{"name": b.get("name", ""), "protected": bool(b.get("protected"))} for b in branches[:12]]


def sync_repository_data(token: str, repository) -> list[str]:
    """Refresh metadata, branches and commits. Partial failures return warnings."""
    warnings = []
    detail = get_repository(token, repository.full_name)
    repository.name = detail.get("name") or repository.name
    repository.full_name = detail.get("full_name") or repository.full_name
    repository.html_url = detail.get("html_url") or repository.html_url
    repository.description = (detail.get("description") or "")[:800]
    repository.default_branch = detail.get("default_branch") or ""
    repository.private = bool(detail.get("private"))
    repository.language = detail.get("language") or ""
    repository.stargazers_count = int(detail.get("stargazers_count") or 0)
    repository.forks_count = int(detail.get("forks_count") or 0)
    repository.open_issues_count = int(detail.get("open_issues_count") or 0)
    try:
        branches = _request(f"{settings.GITHUB_API_URL}/repos/{repository.full_name}/branches?per_page=12", token=token)
        repository.branches = _short_branches(branches)
    except GitHubError as exc:
        warnings.append(f"Branches could not be refreshed: {exc.message}")
    try:
        commits = _request(f"{settings.GITHUB_API_URL}/repos/{repository.full_name}/commits?per_page=8", token=token)
        repository.recent_commits = _short_commits(commits)
        if repository.recent_commits:
            last = parse_datetime(repository.recent_commits[0].get("date") or "")
            repository.last_committed_at = last
    except GitHubError as exc:
        warnings.append(f"Commits could not be refreshed: {exc.message}")
    repository.last_synced_at = timezone.now()
    repository.save()
    return warnings
