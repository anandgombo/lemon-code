"""Small service functions for cross-app side effects."""
from django.apps import apps
from django.contrib.contenttypes.models import ContentType


def log_activity(user, action, description, *, project=None, obj=None, metadata=None):
    ActivityLog = apps.get_model("projects", "ActivityLog")
    content_type, object_id = None, None
    if obj is not None:
        content_type = ContentType.objects.get_for_model(obj)
        object_id = obj.pk
    return ActivityLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        project=project,
        action=action,
        description=description[:500],
        content_type=content_type,
        object_id=object_id,
        metadata=metadata or {},
    )


def notify(recipient, verb, *, actor=None, project=None, message="", url="", dedupe_minutes=0):
    """Create a notification. Optionally collapse duplicates inside a time window."""
    from datetime import timedelta

    from django.utils import timezone

    from projects.models import Notification

    if not recipient or (actor and recipient.pk == actor.pk):
        return None
    qs = Notification.objects.filter(recipient=recipient, verb=verb, project=project, is_read=False)
    if dedupe_minutes:
        qs = qs.filter(created_at__gte=timezone.now() - timedelta(minutes=dedupe_minutes))
    existing = qs.first()
    if existing:
        existing.message = message[:500] or existing.message
        existing.url = url[:300] or existing.url
        existing.save(update_fields=["message", "url"])
        return existing
    return Notification.objects.create(
        recipient=recipient,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        project=project,
        verb=verb,
        message=message[:500],
        url=url[:300],
    )


def notify_project_managers(project, verb, *, actor=None, message="", url="", exclude=None, dedupe_minutes=0):
    """Notify the owner and project/team managers, excluding the actor."""
    ids = {project.owner_id}
    ids.update(project.memberships.filter(role="manager").values_list("user_id", flat=True))
    if project.team_id:
        ids.update(project.team.memberships.filter(role__in=["owner", "admin"]).values_list("user_id", flat=True))
    User = apps.get_model("accounts", "User")
    results = []
    for user in User.objects.filter(id__in=ids, is_active=True):
        if exclude and user.pk == exclude.pk:
            continue
        results.append(notify(user, verb, actor=actor, project=project, message=message, url=url, dedupe_minutes=dedupe_minutes))
    return [n for n in results if n]
