from collections import OrderedDict
from datetime import date, datetime, time

from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone

from core.permissions import visible_projects, visible_tasks
from projects.models import ActivityLog, Project


def project_report(user):
    return (
        visible_projects(user)
        .select_related("team", "owner")
        .annotate(total_tasks=Count("tasks"), done_tasks=Count("tasks", filter=Q(tasks__status="done")))
        .order_by("-updated_at")
    )


def developer_report(user):
    """Per-assignee task statistics for every task the user can see."""
    stats = OrderedDict()
    for task in visible_tasks(user).select_related("assignee").order_by("assignee__first_name", "assignee__username"):
        key = task.assignee_id or 0
        if key not in stats:
            name = task.assignee.display_name if task.assignee else "Unassigned"
            stats[key] = {"name": name, "username": task.assignee.username if task.assignee else "—", "total": 0, "todo": 0, "in_progress": 0, "review": 0, "done": 0, "overdue": 0}
        row = stats[key]
        row["total"] += 1
        row[task.status] += 1
        if task.is_overdue:
            row["overdue"] += 1
    rows = list(stats.values())
    for row in rows:
        row["completion_rate"] = round((row["done"] / row["total"]) * 100) if row["total"] else 0
    rows.sort(key=lambda r: (-r["total"], r["name"]))
    return rows


def monthly_productivity(user, months=6):
    today = timezone.localdate()
    starts = []
    year, month = today.year, today.month
    for _ in range(months):
        starts.append(date(year, month, 1))
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    starts.reverse()
    counts = {(s.year, s.month): 0 for s in starts}
    completed = (
        visible_tasks(user)
        .filter(status="done", completed_at__gte=timezone.make_aware(datetime.combine(starts[0], time.min)))
        .annotate(month=TruncMonth("completed_at"))
        .values("month")
        .annotate(total=Count("id"))
    )
    for item in completed:
        key = (item["month"].year, item["month"].month)
        if key in counts:
            counts[key] = item["total"]
    rows = [{"key": f"{y}-{m:02d}", "label": d.strftime("%b %Y"), "completed": counts[(y, m)]} for d, (y, m) in zip(starts, [(d.year, d.month) for d in starts])]
    peak = max((row["completed"] for row in rows), default=0) or 1
    for row in rows:
        row["height"] = max(4, round((row["completed"] / peak) * 100)) if row["completed"] else 3
    return rows


def overdue_tasks(user):
    return visible_tasks(user).filter(due_date__lt=timezone.localdate()).exclude(status="done").select_related("project", "assignee").order_by("due_date", "-priority")


def dashboard_context(user):
    projects = visible_projects(user)
    tasks = visible_tasks(user)
    today = timezone.localdate()
    active_projects = projects.filter(status=Project.Status.ACTIVE)
    recent_activity = ActivityLog.objects.filter(project__in=projects).select_related("user", "project").order_by("-created_at")[:8]
    upcoming = active_projects.filter(deadline__gte=today).order_by("deadline")[:5]
    my_tasks = tasks.filter(assignee=user).exclude(status="done").order_by("due_date")[:6]
    chart_projects = projects.exclude(status=Project.Status.ARCHIVED).order_by("-progress", "-updated_at")[:6]
    return {
        "total_projects": projects.count(),
        "active_projects": active_projects.count(),
        "completed_tasks": tasks.filter(status="done").count(),
        "pending_tasks": tasks.exclude(status="done").count(),
        "overdue_tasks": tasks.filter(due_date__lt=today).exclude(status="done").count(),
        "in_progress_tasks": tasks.filter(status="in_progress").count(),
        "review_tasks": tasks.filter(status="review").count(),
        "recent_activity": recent_activity,
        "upcoming_deadlines": upcoming,
        "my_tasks": my_tasks,
        "chart_projects": chart_projects,
        "monthly_productivity": monthly_productivity(user),
    }
