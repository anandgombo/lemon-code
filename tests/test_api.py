import pytest
from django.urls import reverse

from tasks.models import Task

pytestmark = pytest.mark.django_db


def test_api_requires_authentication(client):
    response = client.get("/api/projects/")
    assert response.status_code in (401, 403)


def test_token_authentication_and_me(client, developer):
    response = client.post("/api/auth/token/", {"username": "developer", "password": "TestPass!2026"}, content_type="application/json")
    assert response.status_code == 200
    token = response.json()["token"]
    response = client.get("/api/auth/me/", HTTP_AUTHORIZATION=f"Token {token}")
    assert response.status_code == 200
    assert response.json()["username"] == "developer"


def test_project_list_scoped_to_visible_projects(client, auth, developer, other_dev, project, task):
    auth(developer)
    response = client.get("/api/projects/")
    assert response.status_code == 200
    assert [p["slug"] for p in response.json()["results"]] == [project.slug]

    auth(other_dev)
    assert client.get("/api/projects/").json()["results"] == []
    assert client.get(f"/api/projects/{project.pk}/").status_code == 404


def test_api_task_status_patch_tracks_completion(client, auth, developer, task):
    auth(developer)
    response = client.patch(f"/api/tasks/{task.pk}/", {"status": "done"}, content_type="application/json")
    assert response.status_code == 200
    task.refresh_from_db()
    assert task.status == Task.Status.DONE
    assert task.completed_at is not None


def test_api_rejects_archived_status_write(client, auth, manager, project):
    auth(manager)
    response = client.patch(f"/api/projects/{project.pk}/", {"status": "archived"}, content_type="application/json")
    assert response.status_code == 400


def test_developer_cannot_patch_project_via_api(client, auth, developer, project):
    auth(developer)
    response = client.patch(f"/api/projects/{project.pk}/", {"title": "Hijacked"}, content_type="application/json")
    assert response.status_code == 403
    project.refresh_from_db()
    assert project.title == "Lemon Code Web"


def test_api_schema_and_docs_render(client, auth, manager):
    auth(manager)
    assert client.get("/api/schema/").status_code == 200
    assert client.get("/api/docs/").status_code == 200


def test_api_assistant_falls_back_without_key(client, auth, developer):
    auth(developer)
    response = client.post("/api/assistant/", {"action": "task_description", "topic": "Add CSV export"}, content_type="application/json")
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "fallback"
    assert "CSV export" in body["output"]


def test_api_404_uses_error_code_envelope(client, auth, manager):
    auth(manager)
    response = client.get("/api/projects/999999/")
    assert response.status_code == 404
    body = response.json()
    assert "detail" in body
