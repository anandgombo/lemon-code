"""Seed Lemon Code with realistic demo data for local development and portfolio screenshots.

Usage:
    python manage.py seed_demo

The command is idempotent: running it again reuses existing demo users and
projects instead of duplicating them. Passwords below are sample credentials
for local demos only and must never be used in production.
"""
from datetime import timedelta
import os

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User, UserProfile
from core.services import log_activity, notify
from projects.models import Project, ProjectMembership
from snippets.models import CodeSnippet
from tasks.models import Task, TaskComment
from teams.models import Team, TeamMembership

DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "LemonCode!2026")

DEMO_USERS = [
    # username, email, first, last, role, job_title
    ("admin", "admin@lemoncode.dev", "Ananya", "Rao", User.Role.ADMIN, "Platform Administrator"),
    ("pm_priya", "pm@lemoncode.dev", "Priya", "Sharma", User.Role.MANAGER, "Project Manager"),
    ("dev_arjun", "arjun@lemoncode.dev", "Arjun", "Mehta", User.Role.DEVELOPER, "Backend Developer"),
    ("dev_neha", "neha@lemoncode.dev", "Neha", "Verma", User.Role.DEVELOPER, "Full-stack Developer"),
    ("dev_sam", "sam@lemoncode.dev", "Sam", "Thomas", User.Role.DEVELOPER, "Frontend Developer"),
]


class Command(BaseCommand):
    help = "Create demo users, teams, projects, tasks, snippets and notifications."

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        users = {}
        for username, email, first, last, role, job_title in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": email, "first_name": first, "last_name": last, "role": role, "email_verified": True, "is_staff": role == User.Role.ADMIN, "is_superuser": role == User.Role.ADMIN},
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.email_verified = True
                user.save()
                UserProfile.objects.update_or_create(user=user, defaults={"job_title": job_title, "bio": f"{job_title} on the Lemon Code demo workspace."})
            users[username] = user

        admin, pm, arjun, neha, sam = users["admin"], users["pm_priya"], users["dev_arjun"], users["dev_neha"], users["dev_sam"]

        team, _ = Team.objects.get_or_create(slug="platform-engineering", defaults={"name": "Platform Engineering", "owner": pm, "description": "Core product squad building the Lemon Code developer platform."})
        for member, role in [(pm, TeamMembership.Role.OWNER), (admin, TeamMembership.Role.ADMIN), (arjun, TeamMembership.Role.MEMBER), (neha, TeamMembership.Role.MEMBER), (sam, TeamMembership.Role.MEMBER)]:
            TeamMembership.objects.get_or_create(team=team, user=member, defaults={"role": role})

        if Project.objects.exists():
            self._ensure_snippets(neha, admin)
            self.stdout.write(self.style.WARNING("Projects already exist; demo users, team and snippets are in place. Skipping project seeding."))
            return

        # --- Projects -----------------------------------------------------
        p1 = Project.objects.create(
            title="Lemon Code Web Application",
            description="The developer collaboration platform itself: dashboard, projects, kanban tasks, snippets, AI assistant and GitHub integration.",
            team=team, owner=pm, status=Project.Status.ACTIVE, priority=Project.Priority.HIGH,
            start_date=today - timedelta(days=30), deadline=today + timedelta(days=21),
        )
        p2 = Project.objects.create(
            title="REST API v2",
            description="Versioned DRF endpoints with token authentication, throttling, filtering and OpenAPI documentation.",
            team=team, owner=admin, status=Project.Status.ACTIVE, priority=Project.Priority.CRITICAL,
            start_date=today - timedelta(days=18), deadline=today + timedelta(days=10),
        )
        p3 = Project.objects.create(
            title="Analytics Dashboard",
            description="Completion reports, developer workload, monthly productivity charts and CSV exports for managers.",
            team=team, owner=pm, status=Project.Status.PLANNING, priority=Project.Priority.MEDIUM,
            start_date=today + timedelta(days=3), deadline=today + timedelta(days=45),
        )
        p4 = Project.objects.create(
            title="Legacy Data Migration",
            description="Move legacy spreadsheets into normalized PostgreSQL tables with validation reports.",
            team=team, owner=admin, status=Project.Status.COMPLETED, priority=Project.Priority.LOW,
            start_date=today - timedelta(days=90), deadline=today - timedelta(days=10),
        )
        Project.objects.create(
            title="Marketing Website (archived)",
            description="Old landing page kept for reference.",
            team=None, owner=pm, status=Project.Status.ARCHIVED, priority=Project.Priority.LOW,
            start_date=today - timedelta(days=200), deadline=today - timedelta(days=120),
        )
        # Progress is derived from tasks; completed project p4 has no tasks yet, so set it directly.
        p4.progress = 100
        p4.save(update_fields=["progress"])

        for project, members in [
            (p1, [(arjun, "developer"), (neha, "developer"), (sam, "developer")]),
            (p2, [(arjun, "manager"), (neha, "developer")]),
            (p3, [(neha, "manager"), (sam, "viewer")]),
            (p4, [(arjun, "developer")]),
        ]:
            for member, role in members:
                ProjectMembership.objects.get_or_create(project=project, user=member, defaults={"role": role})

        # --- Tasks --------------------------------------------------------
        def add_task(project, title, *, status=Task.Status.TODO, priority=Task.Priority.MEDIUM, assignee=None, due=None, description="", created_by=None):
            return Task.objects.create(
                project=project, title=title, description=description, status=status, priority=priority,
                assignee=assignee, due_date=due, created_by=created_by or pm,
            )

        tasks_p1 = [
            add_task(p1, "Build project kanban board with drag-free column filters", status=Task.Status.DONE, priority=Task.Priority.HIGH, assignee=sam, due=today - timedelta(days=12), description="Render tasks in To Do / In Progress / Review / Done columns with search and status filtering."),
            add_task(p1, "Add email verification on sign-up", status=Task.Status.DONE, priority=Task.Priority.CRITICAL, assignee=arjun, due=today - timedelta(days=8), description="New accounts receive a signed verification link valid for 3 days. Unverified users cannot log in."),
            add_task(p1, "Enforce role-based project permissions", status=Task.Status.REVIEW, priority=Task.Priority.CRITICAL, assignee=arjun, due=today + timedelta(days=2), description="Admins see everything. Project managers can edit, archive and manage members. Developers contribute to tasks in their projects. Viewers are read-only."),
            add_task(p1, "Implement code snippet library with Pygments highlighting", status=Task.Status.IN_PROGRESS, priority=Task.Priority.MEDIUM, assignee=neha, due=today + timedelta(days=5), description="Support Python, Django, JavaScript, SQL, HTML, CSS and Bash snippets with tags, categories and public/private visibility."),
            add_task(p1, "Wire AI assistant with configurable provider and fallback", status=Task.Status.IN_PROGRESS, priority=Task.Priority.HIGH, assignee=neha, due=today + timedelta(days=4), description="Use an OpenAI-compatible chat completions endpoint. When AI_API_KEY is missing or the call fails, run local static analysis/summary fallbacks."),
            add_task(p1, "Task attachments stored privately and served via permission checks", status=Task.Status.TODO, priority=Task.Priority.HIGH, assignee=sam, due=today + timedelta(days=7), description="Files go to PRIVATE_MEDIA_ROOT and downloads only succeed for users who can view the task."),
            add_task(p1, "Dark mode and responsive sidebar polish", status=Task.Status.TODO, priority=Task.Priority.MEDIUM, assignee=sam, due=today - timedelta(days=2), description="Persist theme in localStorage, respect the pre-paint preference, collapse sidebar on mobile with a backdrop."),
            add_task(p1, "Write end-to-end tests for auth and project CRUD", status=Task.Status.TODO, priority=Task.Priority.HIGH, assignee=arjun, due=today + timedelta(days=9), description="Cover sign-up, email verification, login, project create/update/archive/delete and role-based denials."),
            add_task(p1, "Add notification centre with mark-all-read", status=Task.Status.DONE, priority=Task.Priority.MEDIUM, assignee=neha, due=today - timedelta(days=3), description="In-app notifications with unread counter in the topbar and an all/unread tabbed centre."),
        ]
        tasks_p2 = [
            add_task(p2, "Token authentication endpoint and throttling", status=Task.Status.DONE, priority=Task.Priority.HIGH, assignee=arjun, due=today - timedelta(days=6), created_by=admin),
            add_task(p2, "OpenAPI schema with Swagger and ReDoc UI", status=Task.Status.DONE, priority=Task.Priority.MEDIUM, assignee=neha, due=today - timedelta(days=4), created_by=admin),
            add_task(p2, "Filter tasks by project, status, priority and assignee", status=Task.Status.REVIEW, priority=Task.Priority.HIGH, assignee=arjun, due=today - timedelta(days=1), created_by=admin, description="Use django-filter FilterSets with DRF pagination."),
            add_task(p2, "Write API tests for object-level permissions", status=Task.Status.IN_PROGRESS, priority=Task.Priority.CRITICAL, assignee=neha, due=today + timedelta(days=3), created_by=admin, description="A developer must receive 404 or 403 when touching projects, tasks or snippets they cannot access."),
            add_task(p2, "Document pagination and error envelope", status=Task.Status.TODO, priority=Task.Priority.LOW, assignee=arjun, due=today + timedelta(days=6), created_by=admin),
        ]
        tasks_p3 = [
            add_task(p3, "Design monthly productivity chart data", status=Task.Status.TODO, priority=Task.Priority.MEDIUM, assignee=neha, due=today + timedelta(days=12)),
            add_task(p3, "CSV export with formula-injection protection", status=Task.Status.TODO, priority=Task.Priority.HIGH, assignee=sam, due=today + timedelta(days=14)),
            add_task(p3, "Overdue task report for managers", status=Task.Status.TODO, priority=Task.Priority.MEDIUM, assignee=neha, due=today + timedelta(days=18)),
        ]

        # Comments
        TaskComment.objects.create(task=tasks_p1[2], author=pm, body="Please double-check the viewer role: they should be able to comment but not edit tasks.")
        TaskComment.objects.create(task=tasks_p1[2], author=arjun, body="Done. Viewers are read-only for task edits and attachments; comments are still allowed so they can discuss.")
        TaskComment.objects.create(task=tasks_p1[3], author=neha, body="Pygments stylesheet is vendored locally, no CDN needed.")
        TaskComment.objects.create(task=tasks_p2[2], author=admin, body="Make sure the archived status cannot be written through the API; use the archive action instead.")

        # Notifications for the demo accounts
        notify(arjun, f"assigned you \u201cEnforce role-based project permissions\u201d", actor=pm, project=p1, message=f"Due {today + timedelta(days=2):%d %b %Y}", url=p1.get_absolute_url())
        notify(neha, f"assigned you \u201cImplement code snippet library with Pygments highlighting\u201d", actor=pm, project=p1, message=f"Due {today + timedelta(days=5):%d %b %Y}", url=p1.get_absolute_url())
        notify(pm, f"completed \u201cBuild project kanban board with drag-free column filters\u201d", actor=sam, project=p1, message="Status changed to Done.", url=p1.get_absolute_url())
        notify(pm, "submitted \u201cEnforce role-based project permissions\u201d for review", actor=arjun, project=p1, message="A task is waiting for review.", url=p1.get_absolute_url())
        notify(admin, "submitted \u201cFilter tasks by project, status, priority and assignee\u201d for review", actor=arjun, project=p2, message="A task is waiting for review.", url=p2.get_absolute_url())

        # Activity feed
        log_activity(pm, "created", "pm_priya created project Lemon Code Web Application", project=p1, obj=p1)
        log_activity(admin, "created", "admin created project REST API v2", project=p2, obj=p2)
        log_activity(pm, "created", "pm_priya created project Analytics Dashboard", project=p3, obj=p3)
        for task in tasks_p1[:5]:
            log_activity(task.assignee or pm, "created", f"{task.assignee or pm} created task \u201c{task.title}\u201d", project=p1, obj=task)
        log_activity(arjun, "completed", "dev_arjun completed task \u201cAdd email verification on sign-up\u201d", project=p1, obj=tasks_p1[1])
        log_activity(sam, "completed", "dev_sam completed task \u201cBuild project kanban board with drag-free column filters\u201d", project=p1, obj=tasks_p1[0])

        self._ensure_snippets(neha, admin)
        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"Demo password for all accounts: {DEMO_PASSWORD}")
        self.stdout.write("Accounts: admin, pm_priya, dev_arjun, dev_neha, dev_sam")

    def _ensure_snippets(self, owner, admin):
        snippets = [
            {
                "title": "Pagination helper for Django function views",
                "description": "Paginate a queryset with a validated page number and expose the Page object to the template.",
                "language": CodeSnippet.Language.DJANGO,
                "category": CodeSnippet.Category.UTILITY,
                "tags": "django, pagination, views",
                "is_public": True,
                "code": (
                    "from django.core.paginator import Paginator\n"
                    "from django.shortcuts import render\n\n"
                    "def project_list(request):\n"
                    "    projects = Project.objects.select_related('owner').order_by('-updated_at')\n"
                    "    page = Paginator(projects, 12).get_page(request.GET.get('page'))\n"
                    "    return render(request, 'projects/project_list.html', {'page_obj': page, 'projects': page})\n"
                ),
                "owner": owner,
            },
            {
                "title": "DRF ViewSet with per-action permissions",
                "description": "Restrict writes to managers while keeping reads open to any authenticated team member.",
                "language": CodeSnippet.Language.PYTHON,
                "category": CodeSnippet.Category.API,
                "tags": "django, drf, permissions, api",
                "is_public": True,
                "code": (
                    "from rest_framework import viewsets, permissions\n\n"
                    "class ProjectViewSet(viewsets.ModelViewSet):\n"
                    "    serializer_class = ProjectSerializer\n\n"
                    "    def get_queryset(self):\n"
                    "        return visible_projects(self.request.user)\n\n"
                    "    def get_permissions(self):\n"
                    "        if self.action in {'create', 'update', 'partial_update', 'destroy'}:\n"
                    "            return [permissions.IsAuthenticated(), IsProjectManager()]\n"
                    "        return [permissions.IsAuthenticated()]\n"
                ),
                "owner": owner,
            },
            {
                "title": "Fetch JSON with async/await and error handling",
                "description": "Small wrapper around fetch that throws on non-2xx responses and parses JSON safely.",
                "language": CodeSnippet.Language.JAVASCRIPT,
                "category": CodeSnippet.Category.FRONTEND,
                "tags": "javascript, fetch, async",
                "is_public": True,
                "code": (
                    "async function apiGet(url) {\n"
                    "  const response = await fetch(url, { headers: { Accept: 'application/json' } });\n"
                    "  if (!response.ok) {\n"
                    "    throw new Error(`Request failed with status ${response.status}`);\n"
                    "  }\n"
                    "  return response.json();\n"
                    "}\n\n"
                    "apiGet('/api/tasks/?status=in_progress')\n"
                    "  .then((data) => console.log(data.results))\n"
                    "  .catch((error) => console.error(error));\n"
                ),
                "owner": owner,
            },
            {
                "title": "Overdue tasks per project",
                "description": "Group open, past-due tasks by project for a manager's morning review.",
                "language": CodeSnippet.Language.SQL,
                "category": CodeSnippet.Category.DATABASE,
                "tags": "sql, reporting, postgresql",
                "is_public": True,
                "code": (
                    "SELECT p.title AS project,\n"
                    "       COUNT(*) FILTER (WHERE t.status <> 'done' AND t.due_date < CURRENT_DATE) AS overdue_tasks,\n"
                    "       COUNT(*) AS total_tasks\n"
                    "FROM projects_project p\n"
                    "LEFT JOIN tasks_task t ON t.project_id = p.id\n"
                    "WHERE p.status NOT IN ('archived')\n"
                    "GROUP BY p.id, p.title\n"
                    "ORDER BY overdue_tasks DESC;\n"
                ),
                "owner": admin,
            },
            {
                "title": "Private notes: local Postgres connection",
                "description": "Private snippet example kept only for its owner.",
                "language": CodeSnippet.Language.BASH,
                "category": CodeSnippet.Category.DEVOPS,
                "tags": "postgres, local-dev",
                "is_public": False,
                "code": (
                    "# Starts a throwaway PostgreSQL 16 container for local development\n"
                    "docker run --name lemoncode-pg -e POSTGRES_USER=lemoncode \\\n"
                    "  -e POSTGRES_PASSWORD=lemoncode -e POSTGRES_DB=lemoncode \\\n"
                    "  -p 5432:5432 -d postgres:16\n"
                ),
                "owner": owner,
            },
        ]
        for data in snippets:
            CodeSnippet.objects.get_or_create(title=data["title"], owner=data["owner"], defaults={k: v for k, v in data.items() if k not in {"title", "owner"}})
