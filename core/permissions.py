"""Central authorization helpers used by HTML views and the REST API."""
from django.db.models import Q


def visible_projects(user):
    from projects.models import Project

    if not user.is_authenticated:
        return Project.objects.none()
    if user.is_admin:
        return Project.objects.all()
    return Project.objects.filter(
        Q(owner=user)
        | Q(memberships__user=user)
        | Q(team__memberships__user=user)
    ).distinct()


def visible_tasks(user):
    from tasks.models import Task

    return Task.objects.filter(project__in=visible_projects(user)).distinct()


def visible_teams(user):
    from teams.models import Team

    if not user.is_authenticated:
        return Team.objects.none()
    if user.is_admin:
        return Team.objects.all()
    return Team.objects.filter(Q(owner=user) | Q(memberships__user=user)).distinct()


def can_view_project(user, project) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_admin or project.owner_id == user.id:
        return True
    if project.memberships.filter(user=user).exists():
        return True
    return bool(project.team_id and project.team.memberships.filter(user=user).exists())


def can_manage_project(user, project) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_admin or project.owner_id == user.id:
        return True
    if project.memberships.filter(user=user, role="manager").exists():
        return True
    if project.team_id:
        return project.team.memberships.filter(user=user, role__in=["owner", "admin"]).exists()
    return False


def can_delete_project(user, project) -> bool:
    return bool(user.is_authenticated and (user.is_admin or project.owner_id == user.id))


def can_contribute_project(user, project) -> bool:
    """Viewers can read a project, but not change its tasks."""
    if can_manage_project(user, project):
        return True
    if not can_view_project(user, project):
        return False
    if project.memberships.filter(user=user, role="viewer").exists():
        return False
    return True


def assignable_users(project):
    from accounts.models import User

    ids = {project.owner_id}
    ids.update(project.memberships.values_list("user_id", flat=True))
    if project.team_id:
        ids.update(project.team.memberships.values_list("user_id", flat=True))
    return User.objects.filter(id__in=ids, is_active=True).order_by("first_name", "username")


def can_manage_team(user, team) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_admin or team.owner_id == user.id:
        return True
    return team.memberships.filter(user=user, role__in=["owner", "admin"]).exists()


def can_view_snippet(user, snippet) -> bool:
    return bool(snippet.is_public or (user.is_authenticated and (user.is_admin or snippet.owner_id == user.id)))
