"""Storage for files that must never be reachable through a public URL."""
from django.conf import settings
from django.core.files.storage import FileSystemStorage


def private_media_root():
    return getattr(settings, "PRIVATE_MEDIA_ROOT", settings.BASE_DIR / "private_media")


class PrivateMediaStorage(FileSystemStorage):
    """Stores files outside MEDIA_ROOT; downloads go through an authorised Django view."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("location", private_media_root())
        kwargs.setdefault("base_url", "/private-media/")
        super().__init__(*args, **kwargs)
