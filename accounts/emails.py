from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from core.tasks import queue_email

from .tokens import email_verification_token


def build_verification_url(request, user):
    uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
    token = email_verification_token.make_token(user)
    path = reverse("accounts:verify_email", kwargs={"uidb64": uidb64, "token": token})
    return request.build_absolute_uri(path)


def send_verification_email(request, user):
    url = build_verification_url(request, user)
    context = {"user": user, "verification_url": url, "site_url": settings.SITE_URL}
    subject = "Verify your Lemon Code email"
    text = render_to_string("accounts/emails/verify_email.txt", context)
    html = render_to_string("accounts/emails/verify_email.html", context)
    queue_email(subject, text, [user.email], html_message=html)
    return url


def send_team_invitation_email(request, invitation):
    accept_url = request.build_absolute_uri(reverse("teams:accept_invitation", kwargs={"token": invitation.token}))
    context = {"invitation": invitation, "team": invitation.team, "accept_url": accept_url, "site_url": settings.SITE_URL}
    subject = f"You're invited to join {invitation.team.name} on Lemon Code"
    text = render_to_string("teams/emails/invitation.txt", context)
    html = render_to_string("teams/emails/invitation.html", context)
    queue_email(subject, text, [invitation.email], html_message=html)
    return accept_url
