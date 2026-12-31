from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.permissions import can_contribute_project, can_manage_project, can_view_project, visible_projects, visible_tasks
from core.services import log_activity, notify, notify_project_managers
from projects.models import ActivityLog, Project

from .forms import AttachmentForm, TaskCommentForm, TaskFilterForm, TaskForm
from .models import Task, TaskAttachment, TaskComment


@login_required
def task_list(request):
    form = TaskFilterForm(request.GET or None, user=request.user)
    tasks = visible_tasks(request.user).select_related("project", "assignee", "created_by")
    if form.is_valid():
        data = form.cleaned_data
        if data.get("q"):
            tasks = tasks.filter(Q(title__icontains=data["q"]) | Q(description__icontains=data["q"]))
        if data.get("project"):
            tasks = tasks.filter(project=data["project"])
        if data.get("status"):
            tasks = tasks.filter(status=data["status"])
        if data.get("priority"):
            tasks = tasks.filter(priority=data["priority"])
        if data.get("assignee"):
            tasks = tasks.filter(assignee=data["assignee"])
        if data.get("overdue"):
            tasks = tasks.filter(due_date__lt=timezone.localdate()).exclude(status=Task.Status.DONE)
    page = Paginator(tasks.order_by("-updated_at"), 15).get_page(request.GET.get("page"))
    return render(request, "tasks/task_list.html", {"page_obj": page, "tasks": page.object_list, "form": form})


@login_required
def task_create(request):
    initial = {}
    project_id = request.GET.get("project")
    if project_id and project_id.isdigit():
        project = visible_projects(request.user).filter(pk=project_id).first()
        if project and can_contribute_project(request.user, project):
            initial["project"] = project
    form = TaskForm(request.POST or None, user=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        task = form.save(commit=False)
        if not can_contribute_project(request.user, task.project):
            raise PermissionDenied("You cannot add tasks to this project.")
        task.created_by = request.user
        task.save()
        log_activity(request.user, "created", f"{request.user.username} created task “{task.title}”", project=task.project, obj=task)
        if task.assignee and task.assignee_id != request.user.id:
            notify(task.assignee, f"assigned you “{task.title}”", actor=request.user, project=task.project, message=f"Due {task.due_date:%d %b %Y}" if task.due_date else "No due date set.", url=reverse("tasks:detail", args=[task.pk]))
        messages.success(request, "Task created.")
        return redirect("tasks:detail", pk=task.pk)
    return render(request, "tasks/task_form.html", {"form": form, "page_title": "Create task", "submit_label": "Create task"})


@login_required
def task_detail(request, pk):
    task = get_object_or_404(visible_tasks(request.user).select_related("project", "project__owner", "assignee", "created_by"), pk=pk)
    content_type = ContentType.objects.get_for_model(Task)
    timeline = ActivityLog.objects.filter(content_type=content_type, object_id=task.pk).select_related("user")[:30]
    can_edit = can_contribute_project(request.user, task.project) and not task.project.is_archived
    return render(
        request,
        "tasks/task_detail.html",
        {
            "task": task,
            "project": task.project,
            "comments": task.comments.select_related("author", "author__profile"),
            "attachments": task.attachments.select_related("uploaded_by"),
            "timeline": timeline,
            "comment_form": TaskCommentForm(),
            "attachment_form": AttachmentForm(),
            "can_edit": can_edit,
            "can_manage": can_manage_project(request.user, task.project),
        },
    )


@login_required
def task_edit(request, pk):
    task = get_object_or_404(visible_tasks(request.user).select_related("project"), pk=pk)
    if not can_contribute_project(request.user, task.project) or task.project.is_archived:
        raise PermissionDenied("You do not have permission to edit this task.")
    old_project_id, old_status, old_assignee_id = task.project_id, task.status, task.assignee_id
    form = TaskForm(request.POST or None, instance=task, user=request.user)
    if request.method == "POST" and form.is_valid():
        task = form.save()
        if old_project_id != task.project_id:
            old_project = Project.objects.filter(pk=old_project_id).first()
            if old_project:
                old_project.recalculate_progress()
        log_activity(request.user, "updated", f"{request.user.username} updated task “{task.title}”", project=task.project, obj=task)
        if task.assignee_id and task.assignee_id != old_assignee_id and task.assignee_id != request.user.id:
            notify(task.assignee, f"assigned you “{task.title}”", actor=request.user, project=task.project, url=reverse("tasks:detail", args=[task.pk]))
        if task.status != old_status:
            _notify_status_change(request.user, task, old_status)
        messages.success(request, "Task updated.")
        return redirect("tasks:detail", pk=task.pk)
    return render(request, "tasks/task_form.html", {"form": form, "task": task, "page_title": "Edit task", "submit_label": "Save changes"})


def _notify_status_change(actor, task, old_status):
    if task.status == Task.Status.DONE:
        log_activity(actor, "completed", f"{actor.username} completed task “{task.title}”", project=task.project, obj=task)
        notify_project_managers(task.project, f"completed “{task.title}”", actor=actor, message=f"Status changed from {old_status} to Done.", url=reverse("tasks:detail", args=[task.pk]))
    elif task.status == Task.Status.REVIEW:
        notify_project_managers(task.project, f"submitted “{task.title}” for review", actor=actor, message="A task is waiting for review.", url=reverse("tasks:detail", args=[task.pk]), dedupe_minutes=30)


@login_required
@require_POST
def task_status(request, pk):
    task = get_object_or_404(Task.objects.select_related("project"), pk=pk)
    if not can_view_project(request.user, task.project) or not can_contribute_project(request.user, task.project) or task.project.is_archived:
        raise PermissionDenied("You cannot change this task's status.")
    new_status = request.POST.get("status")
    if new_status not in Task.Status.values:
        messages.error(request, "Invalid task status.")
    else:
        old_status = task.status
        if new_status != old_status:
            task.status = new_status
            task.save()
            log_activity(request.user, "updated", f"{request.user.username} moved “{task.title}” to {task.get_status_display()}", project=task.project, obj=task)
            _notify_status_change(request.user, task, old_status)
            messages.success(request, f"Task moved to {task.get_status_display()}.")
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("tasks:detail", pk=task.pk)


@login_required
@require_POST
def task_delete(request, pk):
    task = get_object_or_404(Task.objects.select_related("project"), pk=pk)
    if not can_contribute_project(request.user, task.project):
        raise PermissionDenied("You cannot delete this task.")
    project = task.project
    title = task.title
    task.delete()
    log_activity(request.user, "deleted", f"{request.user.username} deleted task “{title}”", project=project)
    messages.success(request, f"Task “{title}” deleted.")
    return redirect("projects:detail", slug=project.slug)


@login_required
@require_POST
def add_comment(request, pk):
    task = get_object_or_404(visible_tasks(request.user).select_related("project"), pk=pk)
    if not can_view_project(request.user, task.project):
        raise PermissionDenied("You cannot comment on this task.")
    form = TaskCommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.task = task
        comment.author = request.user
        comment.save()
        log_activity(request.user, "commented", f"{request.user.username} commented on “{task.title}”", project=task.project, obj=task)
        recipients = {task.assignee_id, task.created_by_id} - {None, request.user.id}
        for user_id in recipients:
            user = task.assignee if user_id == task.assignee_id else task.created_by
            notify(user, f"commented on “{task.title}”", actor=request.user, project=task.project, message=comment.body[:180], url=f"{reverse('tasks:detail', args=[task.pk])}#comments", dedupe_minutes=10)
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect(f"{reverse('tasks:detail', args=[task.pk])}#comments")


@login_required
@require_POST
def delete_comment(request, pk, comment_id):
    comment = get_object_or_404(TaskComment.objects.select_related("task", "task__project"), pk=comment_id, task_id=pk)
    task = comment.task
    if not (comment.author_id == request.user.id or can_manage_project(request.user, task.project)):
        raise PermissionDenied("You can only delete your own comments.")
    comment.delete()
    messages.success(request, "Comment deleted.")
    return redirect(f"{reverse('tasks:detail', args=[task.pk])}#comments")


@login_required
@require_POST
def add_attachment(request, pk):
    task = get_object_or_404(visible_tasks(request.user).select_related("project"), pk=pk)
    if not can_contribute_project(request.user, task.project) or task.project.is_archived:
        raise PermissionDenied("You cannot add attachments to this task.")
    form = AttachmentForm(request.POST, request.FILES)
    if form.is_valid():
        attachment = TaskAttachment.objects.create(task=task, uploaded_by=request.user, file=form.cleaned_data["file"])
        log_activity(request.user, "updated", f"{request.user.username} attached {attachment.filename} to “{task.title}”", project=task.project, obj=task)
        messages.success(request, "File attached.")
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect(f"{reverse('tasks:detail', args=[task.pk])}#attachments")


@login_required
def download_attachment(request, pk, attachment_id):
    attachment = get_object_or_404(TaskAttachment.objects.select_related("task", "task__project"), pk=attachment_id, task_id=pk)
    if not can_view_project(request.user, attachment.task.project):
        raise PermissionDenied("You do not have access to this file.")
    if not attachment.file or not attachment.file.storage.exists(attachment.file.name):
        messages.error(request, "This file is no longer available on the server.")
        return redirect("tasks:detail", pk=pk)
    from django.http import FileResponse

    return FileResponse(attachment.file.open("rb"), as_attachment=True, filename=attachment.filename)


@login_required
@require_POST
def delete_attachment(request, pk, attachment_id):
    attachment = get_object_or_404(TaskAttachment.objects.select_related("task", "task__project"), pk=attachment_id, task_id=pk)
    if not (attachment.uploaded_by_id == request.user.id or can_manage_project(request.user, attachment.task.project)):
        raise PermissionDenied("You can only delete files you uploaded.")
    attachment.delete()
    messages.success(request, "Attachment removed.")
    return redirect(f"{reverse('tasks:detail', args=[pk])}#attachments")
