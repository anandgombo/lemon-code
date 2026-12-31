from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.permissions import can_delete_project, can_manage_project, can_view_project, visible_projects
from core.services import log_activity, notify, notify_project_managers
from tasks.models import Task

from .forms import ProjectFilterForm, ProjectForm, ProjectMemberForm
from .models import Project, ProjectMembership


@login_required
def project_list(request):
    form = ProjectFilterForm(request.GET or None)
    projects = visible_projects(request.user).select_related("team", "owner")
    if form.is_valid():
        data = form.cleaned_data
        if data.get("q"):
            projects = projects.filter(Q(title__icontains=data["q"]) | Q(description__icontains=data["q"]) | Q(team__name__icontains=data["q"]))
        if data.get("status"):
            projects = projects.filter(status=data["status"])
        if data.get("priority"):
            projects = projects.filter(priority=data["priority"])
        projects = projects.order_by(data.get("sort") or "-updated_at")
    projects = projects.annotate(task_total=Count("tasks", distinct=True), task_done=Count("tasks", filter=Q(tasks__status="done"), distinct=True))
    page = Paginator(projects, 9).get_page(request.GET.get("page"))
    return render(request, "projects/project_list.html", {"page_obj": page, "projects": page.object_list, "form": form})


@login_required
def project_create(request):
    if not request.user.is_manager:
        raise PermissionDenied("Only project managers and admins can create projects.")
    form = ProjectForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        project = form.save(commit=False)
        project.owner = request.user
        project.save()
        log_activity(request.user, "created", f"{request.user.username} created project {project.title}", project=project, obj=project)
        messages.success(request, f"Project “{project.title}” created.")
        return redirect("projects:detail", slug=project.slug)
    return render(request, "projects/project_form.html", {"form": form, "page_title": "Create project", "submit_label": "Create project"})


@login_required
def project_detail(request, slug):
    project = get_object_or_404(visible_projects(request.user).select_related("team", "owner"), slug=slug)
    tasks = project.tasks.select_related("assignee", "created_by").annotate(comment_count=Count("comments"), attachment_count=Count("attachments"))
    status_filter = request.GET.get("status", "")
    if status_filter in Task.Status.values:
        tasks = tasks.filter(status=status_filter)
    q = request.GET.get("q", "").strip()
    if q:
        tasks = tasks.filter(Q(title__icontains=q) | Q(description__icontains=q))
    columns = [
        {"key": key, "label": label, "tasks": [t for t in tasks if t.status == key]}
        for key, label in Task.Status.choices
    ]
    activities = project.activities.select_related("user").order_by("-created_at")[:12]
    return render(
        request,
        "projects/project_detail.html",
        {
            "project": project,
            "columns": columns,
            "activities": activities,
            "memberships": project.memberships.select_related("user", "user__profile").order_by("role"),
            "member_form": ProjectMemberForm(project=project),
            "can_manage": can_manage_project(request.user, project),
            "can_delete": can_delete_project(request.user, project),
            "can_contribute": can_manage_project(request.user, project) or not project.memberships.filter(user=request.user, role="viewer").exists(),
            "repositories": project.github_repositories.all(),
            "status_filter": status_filter,
            "q": q,
            "task_total": project.tasks.count(),
        },
    )


@login_required
def project_edit(request, slug):
    project = get_object_or_404(Project, slug=slug)
    if not can_manage_project(request.user, project):
        raise PermissionDenied("Only the project owner, managers, or admins can edit this project.")
    form = ProjectForm(request.POST or None, instance=project, user=request.user)
    if request.method == "POST" and form.is_valid():
        project = form.save()
        log_activity(request.user, "updated", f"{request.user.username} updated project {project.title}", project=project, obj=project)
        messages.success(request, "Project updated.")
        return redirect("projects:detail", slug=project.slug)
    return render(request, "projects/project_form.html", {"form": form, "project": project, "page_title": "Edit project", "submit_label": "Save changes"})


@login_required
@require_POST
def project_archive(request, slug):
    project = get_object_or_404(Project, slug=slug)
    if not can_manage_project(request.user, project):
        raise PermissionDenied("Only project managers can archive this project.")
    if project.is_archived:
        project.status = Project.Status.ACTIVE
        project.save()
        log_activity(request.user, "updated", f"{request.user.username} restored project {project.title}", project=project, obj=project)
        messages.success(request, "Project restored to active status.")
    else:
        project.status = Project.Status.ARCHIVED
        project.save()
        log_activity(request.user, "archived", f"{request.user.username} archived project {project.title}", project=project, obj=project)
        messages.success(request, "Project archived. Its data is preserved.")
    return redirect("projects:detail", slug=project.slug)


@login_required
@require_POST
def project_delete(request, slug):
    project = get_object_or_404(Project, slug=slug)
    if not can_delete_project(request.user, project):
        raise PermissionDenied("Only the project owner or an admin can delete this project.")
    title = project.title
    project.delete()
    messages.success(request, f"Project “{title}” and its tasks were deleted.")
    return redirect("projects:list")


@login_required
@require_POST
def add_member(request, slug):
    project = get_object_or_404(Project, slug=slug)
    if not can_manage_project(request.user, project):
        raise PermissionDenied("Only project managers can add members.")
    form = ProjectMemberForm(request.POST, project=project)
    if form.is_valid():
        user = form.user
        ProjectMembership.objects.create(project=project, user=user, role=form.cleaned_data["role"])
        log_activity(request.user, "joined", f"{request.user.username} added {user.username} to project {project.title}", project=project, obj=project)
        notify(user, f"added you to {project.title}", actor=request.user, project=project, message="You can now view this project and its tasks.", url=reverse("projects:detail", args=[project.slug]))
        messages.success(request, f"{user.display_name} added to the project.")
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect("projects:detail", slug=project.slug)


@login_required
@require_POST
def remove_member(request, slug, membership_id):
    project = get_object_or_404(Project, slug=slug)
    if not can_manage_project(request.user, project):
        raise PermissionDenied("Only project managers can remove members.")
    membership = get_object_or_404(ProjectMembership, pk=membership_id, project=project)
    if membership.user_id == project.owner_id:
        messages.error(request, "The project owner cannot be removed. Transfer ownership or delete the project instead.")
        return redirect("projects:detail", slug=project.slug)
    username = membership.user.username
    membership.delete()
    log_activity(request.user, "updated", f"{request.user.username} removed {username} from project {project.title}", project=project, obj=project)
    messages.success(request, f"{username} removed from the project.")
    return redirect("projects:detail", slug=project.slug)
