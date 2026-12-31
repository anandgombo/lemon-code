from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from projects.models import Notification
from reports.services import dashboard_context


def home(request):
    if request.user.is_authenticated:
        return render(request, "core/dashboard.html", {"dashboard": dashboard_context(request.user)})
    return render(request, "core/landing.html")


@login_required
def dashboard(request):
    return render(request, "core/dashboard.html", {"dashboard": dashboard_context(request.user)})


@login_required
def notifications(request):
    queryset = request.user.notifications.select_related("actor", "project")
    tab = request.GET.get("tab", "all")
    if tab == "unread":
        queryset = queryset.filter(is_read=False)
    page = Paginator(queryset, 20).get_page(request.GET.get("page"))
    return render(request, "core/notifications.html", {"page_obj": page, "notifications": page.object_list, "tab": tab})


@login_required
@require_POST
def notification_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    target = notification.url
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return redirect(target)
    return redirect("core:notifications")


@login_required
@require_POST
def notifications_read_all(request):
    updated = request.user.notifications.filter(is_read=False).update(is_read=True)
    messages.success(request, f"Marked {updated} notification{'s' if updated != 1 else ''} as read.")
    return redirect("core:notifications")
