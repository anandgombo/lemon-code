import logging

from celery import shared_task
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


@shared_task(name="core.send_email")
def send_email_task(subject, message, recipient_list, html_message=None):
    return send_mail(subject, message, None, recipient_list, html_message=html_message, fail_silently=False)


def queue_email(subject, message, recipient_list, html_message=None):
    """Queue email through Celery, falling back to synchronous delivery."""
    try:
        send_email_task.delay(subject, message, recipient_list, html_message=html_message)
    except Exception:  # broker unavailable: email must not break the request
        logger.exception("Celery broker unavailable; sending email synchronously")
        send_mail(subject, message, None, recipient_list, html_message=html_message, fail_silently=False)
