import pytest
from django.urls import reverse

from projects.models import Project, ProjectMembership
from tasks.models import Task, TaskComment

pytestmark = pytest.mark.django_db


def test_manager_creates_project(client, auth, manager, team):
    auth(manager)
    response = client.post(
        reverse("projects:create"),
        {"title": "New SaaS Project", "description": "Something real", "team": team.pk, "status": "active", "priority": "high"},
    )
    project = Project.objects.get(title="New SaaS Project")
    assert response.status_code == 302
    assert project.owner == manager
    assert project.slug == "new-saas-project"
    assert project.activities.filter(action="created").exists()


def test_invalid_priority_rejected(client, auth, manager):
    auth(manager)
    response = client.post(reverse("projects:create"), {"title": "Bad", "priority": "urgent"})
    assert response.status_code == 200
    assert not Project.objects.filter(title="Bad").exists()


def test_project_edit_and_archive_by_manager(client, auth, manager, project):
    auth(manager)
    response = client.post(reverse("projects:edit", args=[project.slug]), {"title": "Renamed Project", "status": "active", "priority": "medium"})
    assert response.status_code == 302
    project.refresh_from_db()
    assert project.title == "Renamed Project"

    client.post(reverse("projects:archive", args=[project.slug]))
    project.refresh_from_db()
    assert project.status == Project.Status.ARCHIVED
    assert project.archived_at is not None

    client.post(reverse("projects:archive", args=[project.slug]))
    project.refresh_from_db()
    assert project.status == Project.Status.ACTIVE
    assert project.archived_at is None


def test_developer_cannot_edit_or_delete_project(client, auth, developer, project):
    auth(developer)
    assert client.get(reverse("projects:edit", args=[project.slug])).status_code == 403
    assert client.post(reverse("projects:archive", args=[project.slug])).status_code == 403
    assert client.post(reverse("projects:delete", args=[project.slug])).status_code == 403
    assert Project.objects.filter(pk=project.pk).exists()


def test_project_owner_can_delete_project(client, auth, manager, project, task):
    auth(manager)
    response = client.post(reverse("projects:delete", args=[project.slug]))
    assert response.status_code == 302
    assert not Project.objects.filter(pk=project.pk).exists()
    assert not Task.objects.filter(pk=task.pk).exists()


def test_task_list_only_shows_visible_tasks(client, auth, other_dev, task):
    auth(other_dev)
    response = client.get(reverse("tasks:list"))
    assert response.status_code == 200
    assert task not in response.context["page_obj"].object_list


def test_developer_moves_task_status_and_completes_it(client, auth, developer, task):
    auth(developer)
    response = client.post(reverse("tasks:status", args=[task.pk]), {"status": "done"})
    assert response.status_code == 302
    task.refresh_from_db()
    assert task.status == Task.Status.DONE
    assert task.completed_at is not None
    assert task.project.activities.filter(action="updated").exists()


def test_invalid_task_status_is_ignored(client, auth, developer, task):
    auth(developer)
    client.post(reverse("tasks:status", args=[task.pk]), {"status": "cancelled"})
    task.refresh_from_db()
    assert task.status == Task.Status.IN_PROGRESS


def test_viewer_cannot_change_task_status(client, auth, other_dev, project, task):
    ProjectMembership.objects.create(project=project, user=other_dev, role=ProjectMembership.Role.VIEWER)
    auth(other_dev)
    assert client.post(reverse("tasks:status", args=[task.pk]), {"status": "done"}).status_code == 403
    task.refresh_from_db()
    assert task.status == Task.Status.IN_PROGRESS


def test_comment_creates_comment_and_notifies_assignee(client, auth, manager, task, developer):
    auth(manager)
    response = client.post(reverse("tasks:add_comment", args=[task.pk]), {"body": "Looks good, keep going."})
    assert response.status_code in (200, 302)
    comment = TaskComment.objects.get(task=task, author=manager, body="Looks good, keep going.")
    assert comment is not None
    assert developer.notifications.filter(verb__icontains="commented").exists()


def test_outsider_cannot_open_task(client, auth, other_dev, task):
    auth(other_dev)
    assert client.get(reverse("tasks:detail", args=[task.pk])).status_code == 404
