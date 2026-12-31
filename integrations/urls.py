from django.urls import path

from . import views

app_name = "integrations"

urlpatterns = [
    path("github/", views.integration_index, name="index"),
    path("github/connect/", views.github_connect, name="connect"),
    path("github/callback/", views.github_callback, name="callback"),
    path("github/disconnect/", views.github_disconnect, name="disconnect"),
    path("github/link/", views.link_repository, name="link"),
    path("github/<int:pk>/sync/", views.sync_repository, name="sync"),
    path("github/<int:pk>/unlink/", views.unlink_repository, name="unlink"),
]
