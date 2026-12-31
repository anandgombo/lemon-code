import secrets as py_secrets

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.permissions import can_manage_project, visible_projects
from core.services import log_activity

from . import services
from .models import GitHubRepository

TOKEN_SESSION_KEY = "github_access_token"
USER_SESSION_KEY = "github_user"
STATE_SESSION_KEY = "github_oauth_state"


@login_required
def integration_index(request):
    token = request.session.get(TOKEN_SESSION_KEY)
    repositories, github_error = [], ""
    if token:
        try:
            repositories = services.list_user_repositories(token)
        except services.GitHubError as exc:
            github_error = exc.message
            if exc.status == 401:
                request.session.pop(TOKEN_SESSION_KEY, None)
                request.session.pop(USER_SESSION_KEY, None)
                token = None
    linked = list(GitHubRepository.objects.filter(project__in=visible_projects(request.user)).select_related("project", "linked_by").order_by("-last_synced_at"))
    for repo in linked:
        repo.can_manage = can_manage_project(request.user, repo.project)
    return render(
        request,
        "integrations/index.html",
        {
            "oauth_configured": services.oauth_configured(),
            "connected": bool(token),
            "github_user": request.session.get(USER_SESSION_KEY, {}),
            "repositories": repositories,
            "github_error": github_error,
            "linked": linked,
            "linked_repo_ids": {repo.repo_id for repo in linked},
            "manageable_projects": [p for p in visible_projects(request.user) if can_manage_project(request.user, p)],
        },
    )


@login_required
def github_connect(request):
    if not services.oauth_configured():
        messages.error(request, "GitHub OAuth is not configured on this server. Add GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET to the environment.")
        return redirect("integrations:index")
    state = services.new_state()
    request.session[STATE_SESSION_KEY] = state
    return redirect(services.build_authorize_url(state))


@login_required
def github_callback(request):
    error = request.GET.get("error")
    if error:
        messages.error(request, request.GET.get("error_description") or "GitHub sign-in was cancelled.")
        return redirect("integrations:index")
    state = request.GET.get("state", "")
    expected = request.session.pop(STATE_SESSION_KEY, "")
    if not state or not expected or not py_secrets.compare_digest(state, expected):
        messages.error(request, "GitHub sign-in could not be verified (invalid OAuth state). Please try connecting again.")
        return redirect("integrations:index")
    code = request.GET.get("code", "")
    if not code:
        messages.error(request, "GitHub did not return an authorization code.")
        return redirect("integrations:index")
    try:
        token = services.exchange_code_for_token(code)
        user = services.get_authenticated_user(token)
    except services.GitHubError as exc:
        messages.error(request, exc.message)
        return redirect("integrations:index")
    request.session[TOKEN_SESSION_KEY] = token
    request.session[USER_SESSION_KEY] = {"login": user.get("login", ""), "name": user.get("name") or user.get("login", ""), "avatar_url": user.get("avatar_url", "")}
    profile = request.user.profile
    if user.get("login") and not profile.github_username:
        profile.github_username = user["login"][:39]
        profile.save(update_fields=["github_username"])
    log_activity(request.user, "updated", f"{request.user.username} connected their GitHub account")
    messages.success(request, f"Connected GitHub as @{user.get('login', 'unknown')}. Your token is kept only in this session.")
    return redirect("integrations:index")


@login_required
@require_POST
def github_disconnect(request):
    request.session.pop(TOKEN_SESSION_KEY, None)
    request.session.pop(USER_SESSION_KEY, None)
    request.session.pop(STATE_SESSION_KEY, None)
    messages.success(request, "GitHub disconnected. Linked repositories already saved stay in their projects.")
    return redirect("integrations:index")


def _handle_github_error(request, exc):
    messages.error(request, exc.message)
    if exc.status == 401:
        request.session.pop(TOKEN_SESSION_KEY, None)
        request.session.pop(USER_SESSION_KEY, None)


@login_required
@require_POST
def link_repository(request):
    project = get_object_or_404(visible_projects(request.user), pk=request.POST.get("project"))
    if not can_manage_project(request.user, project):
        raise PermissionDenied("Only project managers can link repositories.")
    token = request.session.get(TOKEN_SESSION_KEY)
    if not token:
        messages.error(request, "Connect your GitHub account before linking a repository.")
        return redirect("integrations:index")
    full_name = (request.POST.get("full_name") or "").strip().strip("/")
    try:
        detail = services.get_repository(token, full_name)
    except services.GitHubError as exc:
        _handle_github_error(request, exc)
        return redirect("integrations:index")
    existing = GitHubRepository.objects.filter(repo_id=detail["id"]).exclude(project=project).select_related("project").first()
    if existing:
        messages.error(request, f"This repository is already linked to project “{existing.project.title}”.")
        return redirect("integrations:index")
    repository, _ = GitHubRepository.objects.update_or_create(
        project=project,
        repo_id=detail["id"],
        defaults={
            "linked_by": request.user,
            "name": detail.get("name") or full_name.split("/")[-1],
            "full_name": detail.get("full_name") or full_name,
            "html_url": detail.get("html_url") or f"https://github.com/{full_name}",
            "description": (detail.get("description") or "")[:800],
            "default_branch": detail.get("default_branch") or "",
            "private": bool(detail.get("private")),
            "language": detail.get("language") or "",
            "stargazers_count": int(detail.get("stargazers_count") or 0),
            "forks_count": int(detail.get("forks_count") or 0),
            "open_issues_count": int(detail.get("open_issues_count") or 0),
        },
    )
    try:
        warnings = services.sync_repository_data(token, repository)
    except services.GitHubError as exc:
        warnings = [exc.message]
    log_activity(request.user, "linked", f"{request.user.username} linked repository {repository.full_name} to {project.title}", project=project, obj=project)
    messages.success(request, f"Linked {repository.full_name} to “{project.title}”." + (f" {' '.join(warnings)}" if warnings else ""))
    return redirect("integrations:index")


@login_required
@require_POST
def sync_repository(request, pk):
    repository = get_object_or_404(GitHubRepository.objects.select_related("project"), pk=pk)
    if not can_manage_project(request.user, repository.project):
        raise PermissionDenied("Only project managers can sync repositories.")
    token = request.session.get(TOKEN_SESSION_KEY)
    if not token:
        messages.error(request, "Connect your GitHub account to refresh repository data.")
        return redirect("integrations:index")
    try:
        warnings = services.sync_repository_data(token, repository)
    except services.GitHubError as exc:
        _handle_github_error(request, exc)
        return redirect("integrations:index")
    messages.success(request, f"Repository {repository.full_name} refreshed." + (f" {' '.join(warnings)}" if warnings else ""))
    return redirect("integrations:index")


@login_required
@require_POST
def unlink_repository(request, pk):
    repository = get_object_or_404(GitHubRepository.objects.select_related("project"), pk=pk)
    if not can_manage_project(request.user, repository.project):
        raise PermissionDenied("Only project managers can unlink repositories.")
    project, full_name = repository.project, repository.full_name
    repository.delete()
    log_activity(request.user, "updated", f"{request.user.username} unlinked repository {full_name} from {project.title}", project=project, obj=project)
    messages.success(request, f"Unlinked {full_name}. Nothing was changed on GitHub.")
    return redirect("integrations:index")
