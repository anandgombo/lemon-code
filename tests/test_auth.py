import re
from urllib.parse import urlparse

import pytest
from django.core import mail
from django.urls import reverse

from accounts.models import User

pytestmark = pytest.mark.django_db


def test_signup_creates_unverified_user_and_sends_email(client):
    response = client.post(
        reverse("accounts:signup"),
        {"first_name": "New", "last_name": "Dev", "username": "newdev", "email": "newdev@example.com", "role": "developer", "password1": "Str0ngPass!23", "password2": "Str0ngPass!23", "terms": "on"},
    )
    assert response.status_code == 302
    assert response.url == reverse("accounts:verify_email_sent")
    user = User.objects.get(username="newdev")
    assert user.email_verified is False
    assert len(mail.outbox) == 1
    assert "verify" in mail.outbox[0].body.lower()


def test_signup_rejects_mismatched_passwords(client):
    response = client.post(
        reverse("accounts:signup"),
        {"first_name": "Bad", "last_name": "Dev", "username": "baddev", "email": "bad@example.com", "role": "developer", "password1": "Str0ngPass!23", "password2": "Different!23", "terms": "on"},
    )
    assert response.status_code == 200
    assert not User.objects.filter(username="baddev").exists()


def test_email_verification_link_marks_user_verified(client):
    client.post(
        reverse("accounts:signup"),
        {"first_name": "Verify", "last_name": "Dev", "username": "verifydev", "email": "verify@example.com", "role": "developer", "password1": "Str0ngPass!23", "password2": "Str0ngPass!23", "terms": "on"},
    )
    match = re.search(r"https?://[^\s]+verify-email/[^\s]+", mail.outbox[0].body)
    assert match, "verification email must contain a link"
    response = client.get(urlparse(match.group(0)).path)
    assert response.status_code == 302
    assert User.objects.get(username="verifydev").email_verified is True


def test_invalid_verification_link_shows_failure_page(client):
    response = client.get(reverse("accounts:verify_email", args=["bad", "token"]))
    assert response.status_code == 200
    assert "accounts/verify_email_failed.html" in [t.name for t in response.templates]


def test_login_and_logout_flow(client, developer):
    response = client.post(reverse("accounts:login"), {"username": "developer", "password": "TestPass!2026"})
    assert response.status_code == 302
    assert response.url == reverse("core:dashboard")
    response = client.get(reverse("core:dashboard"))
    assert response.status_code == 200
    # Logout is POST-only.
    assert client.get(reverse("accounts:logout")).status_code == 405
    response = client.post(reverse("accounts:logout"))
    assert response.status_code == 302
    assert client.get(reverse("core:dashboard")).status_code == 302


def test_password_reset_sends_email(client, developer):
    response = client.post(reverse("accounts:password_reset"), {"email": developer.email})
    assert response.status_code == 302
    assert len(mail.outbox) == 1


def test_profile_requires_login(client):
    response = client.get(reverse("accounts:profile"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_role_permissions_on_project_create(client, auth, developer, manager):
    auth(developer)
    assert client.get(reverse("projects:create")).status_code == 403
    auth(manager)
    assert client.get(reverse("projects:create")).status_code == 200


def test_outsider_cannot_view_project(client, auth, other_dev, project):
    auth(other_dev)
    assert client.get(reverse("projects:detail", args=[project.slug])).status_code == 404
