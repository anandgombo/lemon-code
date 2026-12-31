from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from . import views

app_name = "api"

router = DefaultRouter()
router.register("users", views.UserViewSet, basename="user")
router.register("teams", views.TeamViewSet, basename="team")
router.register("team-members", views.TeamMembershipViewSet, basename="team-membership")
router.register("projects", views.ProjectViewSet, basename="project")
router.register("project-members", views.ProjectMembershipViewSet, basename="project-membership")
router.register("tasks", views.TaskViewSet, basename="task")
router.register("comments", views.TaskCommentViewSet, basename="comment")
router.register("attachments", views.TaskAttachmentViewSet, basename="attachment")
router.register("snippets", views.CodeSnippetViewSet, basename="snippet")
router.register("notifications", views.NotificationViewSet, basename="notification")
router.register("activity", views.ActivityLogViewSet, basename="activity")
router.register("github-repositories", views.GitHubRepositoryViewSet, basename="github-repository")

urlpatterns = [
    path("auth/token/", views.LemonObtainAuthToken.as_view(), name="token"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    path("assistant/", views.AssistantAPIView.as_view(), name="assistant"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="api:schema"), name="docs"),
    path("redoc/", SpectacularRedocView.as_view(url_name="api:schema"), name="redoc"),
    path("", include(router.urls)),
]
