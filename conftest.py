import pytest
from django.test import Client

from accounts.models import User, UserProfile
from projects.models import Project, ProjectMembership
from tasks.models import Task
from teams.models import Team, TeamMembership

PASSWORD = "TestPass!2026"


@pytest.fixture(autouse=True)
def _test_settings(settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.AI_API_KEY = ""
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.MEDIA_ROOT = settings.BASE_DIR / "test-media-tmp"


@pytest.fixture
def make_user(db):
    def _make(username, role=User.Role.DEVELOPER, **extra):
        user = User.objects.create_user(username=username, email=f"{username}@example.com", password=PASSWORD, role=role, email_verified=True, **extra)
        UserProfile.objects.get_or_create(user=user)
        return user

    return _make


@pytest.fixture
def admin_user(make_user):
    return make_user("admin", role=User.Role.ADMIN, is_staff=True, is_superuser=True)


@pytest.fixture
def manager(make_user):
    return make_user("manager", role=User.Role.MANAGER)


@pytest.fixture
def developer(make_user):
    return make_user("developer")


@pytest.fixture
def other_dev(make_user):
    return make_user("outsider")


@pytest.fixture
def team(db, manager, developer):
    team = Team.objects.create(name="Platform", owner=manager)
    TeamMembership.objects.create(team=team, user=manager, role=TeamMembership.Role.OWNER)
    TeamMembership.objects.create(team=team, user=developer, role=TeamMembership.Role.MEMBER)
    return team


@pytest.fixture
def project(db, manager, team):
    project = Project.objects.create(title="Lemon Code Web", team=team, owner=manager, status=Project.Status.ACTIVE, priority=Project.Priority.HIGH)
    ProjectMembership.objects.create(project=project, user=manager, role=ProjectMembership.Role.MANAGER)
    return project


@pytest.fixture
def task(db, project, developer, manager):
    return Task.objects.create(project=project, title="Build kanban board", assignee=developer, created_by=manager, status=Task.Status.IN_PROGRESS, priority=Task.Priority.HIGH)


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def auth(client):
    def _login(user):
        client.force_login(user, backend="accounts.backends.EmailOrUsernameBackend")
        return client

    return _login
