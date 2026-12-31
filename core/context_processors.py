from django.conf import settings


def workspace(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {"PRODUCT_NAME": "Lemon Code", "unread_notifications": 0, "ai_configured": bool(settings.AI_API_KEY)}
    return {
        "PRODUCT_NAME": "Lemon Code",
        "unread_notifications": user.notifications.filter(is_read=False).count(),
        "ai_configured": bool(settings.AI_API_KEY),
        "github_configured": bool(settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET),
    }
