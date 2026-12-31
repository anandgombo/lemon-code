import pytest
from django.urls import reverse

from projects.models import Project
from snippets.models import CodeSnippet

pytestmark = pytest.mark.django_db


def test_private_snippet_hidden_from_other_users(client, auth, other_dev, developer):
    private = CodeSnippet.objects.create(title="Secret helper", code="print('hi')", language="python", owner=developer, is_public=False)
    public = CodeSnippet.objects.create(title="Public helper", code="print('hi')", language="python", owner=developer, is_public=True)

    auth(other_dev)
    response = client.get(reverse("snippets:list"))
    assert list(response.context["snippets"]) == [public]
    assert client.get(reverse("snippets:detail", args=[private.pk])).status_code == 404
    assert client.get(reverse("snippets:detail", args=[public.pk])).status_code == 200


def test_snippet_detail_highlights_code(client, auth, developer):
    snippet = CodeSnippet.objects.create(title="Greeting", code="def hello():\n    return 'world'\n", language="python", owner=developer, is_public=True)
    auth(developer)
    response = client.get(reverse("snippets:detail", args=[snippet.pk]))
    assert response.status_code == 200
    html = response.content.decode()
    assert "<span" in html  # Pygments token markup


def test_reports_csv_export_and_formula_injection_guard(client, auth, manager, project):
    Project.objects.create(title="=CMD()", owner=manager, status=Project.Status.ACTIVE)
    auth(manager)
    response = client.get(reverse("reports:export", args=["projects"]))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert "attachment;" in response["Content-Disposition"]
    body = response.content.decode("utf-8")
    assert body.startswith("\ufeff")
    assert "'=CMD()" in body


def test_reports_page_renders_for_each_role(client, auth, admin_user, manager, developer, project, task):
    for user in (admin_user, manager, developer):
        auth(user)
        response = client.get(reverse("reports:index"))
        assert response.status_code == 200
        assert "Project completion" in response.content.decode()


def test_dashboard_renders(client, auth, developer, project, task):
    auth(developer)
    response = client.get(reverse("core:dashboard"))
    assert response.status_code == 200
    assert response.context["dashboard"]["pending_tasks"] >= 1


def test_assistant_uses_local_fallback_without_api_key(client, auth, developer):
    auth(developer)
    response = client.post(reverse("assistant:index"), {"action": "task_description", "topic": "Add CSV export to reports"})
    assert response.status_code == 200
    result = response.context["result"]
    assert result["source"] == "fallback"
    assert "Add CSV export to reports" in result["output"]
    assert client.get(reverse("assistant:index")).status_code == 200


def test_assistant_requires_topic_for_task_description(client, auth, developer):
    auth(developer)
    response = client.post(reverse("assistant:index"), {"action": "task_description", "topic": ""})
    assert response.status_code == 200
    assert response.context["result"] is None
    assert response.context["form"].errors["topic"]


def test_notifications_mark_read(client, auth, manager, developer):
    from core.services import notify

    note = notify(developer, "assigned you a task", actor=manager, message="Check it out")
    auth(developer)
    response = client.post(reverse("core:notification_read", args=[note.pk]))
    assert response.status_code in (200, 302)
    note.refresh_from_db()
    assert note.is_read is True


def test_landing_page_renders_for_anonymous(client):
    response = client.get(reverse("core:home"))
    assert response.status_code == 200
    assert b"Lemon Code" in response.content
