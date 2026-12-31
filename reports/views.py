import csv

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from . import services


@login_required
def reports_index(request):
    monthly = services.monthly_productivity(request.user, months=12)
    return render(
        request,
        "reports/index.html",
        {
            "projects": services.project_report(request.user),
            "developers": services.developer_report(request.user),
            "monthly": monthly,
            "monthly_max": max((row["completed"] for row in monthly), default=0) or 1,
            "overdue": services.overdue_tasks(request.user),
        },
    )


def _safe(value):
    """Neutralise spreadsheet formula injection in exported cells."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _project_rows(user):
    rows = [["Project", "Team", "Owner", "Status", "Priority", "Progress %", "Total tasks", "Done tasks", "Deadline", "Overdue"]]
    for p in services.project_report(user):
        rows.append([p.title, p.team.name if p.team else "", p.owner.display_name, p.get_status_display(), p.get_priority_display(), p.progress, p.total_tasks, p.done_tasks, p.deadline or "", "Yes" if p.is_overdue else "No"])
    return rows


def _developer_rows(user):
    rows = [["Developer", "Username", "Total tasks", "To Do", "In Progress", "Review", "Done", "Overdue", "Completion %"]]
    for d in services.developer_report(user):
        rows.append([d["name"], d["username"], d["total"], d["todo"], d["in_progress"], d["review"], d["done"], d["overdue"], d["completion_rate"]])
    return rows


def _monthly_rows(user):
    rows = [["Month", "Tasks completed"]]
    for m in services.monthly_productivity(user, months=12):
        rows.append([m["label"], m["completed"]])
    return rows


def _overdue_rows(user):
    rows = [["Task", "Project", "Assignee", "Priority", "Due date", "Days overdue"]]
    today = timezone.localdate()
    for t in services.overdue_tasks(user):
        rows.append([t.title, t.project.title, t.assignee.display_name if t.assignee else "Unassigned", t.get_priority_display(), t.due_date, (today - t.due_date).days])
    return rows


REPORTS = {
    "projects": ("project-completion", _project_rows),
    "developers": ("developer-tasks", _developer_rows),
    "monthly": ("monthly-productivity", _monthly_rows),
    "overdue": ("overdue-tasks", _overdue_rows),
}


@login_required
@require_GET
def export_csv(request, report_type):
    if report_type not in REPORTS:
        raise Http404("Unknown report")
    name, builder = REPORTS[report_type]
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="lemoncode-{name}-{timezone.localdate():%Y-%m-%d}.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    for row in builder(request.user):
        writer.writerow([_safe(cell) for cell in row])
    return response
