from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from projects.models import Project

from .models import Task, TaskAttachment


def _recalculate(project_id):
    project = Project.objects.filter(pk=project_id).first()
    if project:
        project.recalculate_progress()


@receiver(post_save, sender=Task)
def task_saved(sender, instance, **kwargs):
    _recalculate(instance.project_id)


@receiver(post_delete, sender=Task)
def task_deleted(sender, instance, **kwargs):
    _recalculate(instance.project_id)


@receiver(post_delete, sender=TaskAttachment)
def attachment_deleted(sender, instance, **kwargs):
    if instance.file:
        instance.file.delete(save=False)
