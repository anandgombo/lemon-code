from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, mixins, serializers, status, viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from assistant import services as assistant_services
from core.permissions import can_contribute_project, can_manage_project, can_manage_team, can_view_project, visible_projects, visible_tasks, visible_teams
from core.services import log_activity, notify, notify_project_managers
from integrations.models import GitHubRepository
from projects.models import ActivityLog, Notification, Project, ProjectMembership
from snippets.models import CodeSnippet
from tasks.models import Task, TaskAttachment, TaskComment
from tasks.views import _notify_status_change
from teams.models import Team, TeamMembership

from .permissions import (
    ProjectMembershipPermission,
    ProjectPermission,
    SnippetPermission,
    TaskAttachmentPermission,
    TaskCommentPermission,
    TaskPermission,
    TeamMembershipPermission,
    TeamPermission,
)
from .serializers import (
    ActivityLogSerializer,
    CodeSnippetSerializer,
    CurrentUserSerializer,
    GitHubRepositorySerializer,
    NotificationSerializer,
    ProjectMembershipSerializer,
    ProjectSerializer,
    TaskAttachmentSerializer,
    TaskCommentSerializer,
    TaskSerializer,
    TeamMembershipSerializer,
    TeamSerializer,
    UserDirectorySerializer,
)

User = get_user_model()


class LemonObtainAuthToken(ObtainAuthToken):
    """Exchange username (or email) and password for an API token."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = CurrentUserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserDirectorySerializer
    permission_classes = [IsAuthenticated]
    queryset = User.objects.filter(is_active=True).select_related("profile").order_by("first_name", "username")
    search_fields = ["username", "first_name", "last_name"]
    ordering_fields = ["username", "date_joined"]


class TeamViewSet(viewsets.ModelViewSet):
    serializer_class = TeamSerializer
    permission_classes = [IsAuthenticated, TeamPermission]
    filterset_fields = ["owner"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        return (
            visible_teams(self.request.user)
            .select_related("owner")
            .prefetch_related("memberships__user")
            .annotate(member_count=Count("memberships", distinct=True), project_count=Count("projects", distinct=True))
        )

    def perform_create(self, serializer):
        team = serializer.save(owner=self.request.user)
        TeamMembership.objects.get_or_create(team=team, user=self.request.user, defaults={"role": TeamMembership.Role.OWNER})
        log_activity(self.request.user, "created", f"{self.request.user.username} created team {team.name}")

    def perform_update(self, serializer):
        team = serializer.save()
        log_activity(self.request.user, "updated", f"{self.request.user.username} updated team {team.name}")


class TeamMembershipViewSet(viewsets.ModelViewSet):
    serializer_class = TeamMembershipSerializer
    permission_classes = [IsAuthenticated, TeamMembershipPermission]
    filterset_fields = ["team", "role", "user"]

    def get_queryset(self):
        return TeamMembership.objects.filter(team__in=visible_teams(self.request.user)).select_related("team", "user", "user__profile")

    def perform_create(self, serializer):
        membership = serializer.save()
        log_activity(self.request.user, "joined", f"{self.request.user.username} added {membership.user.username} to team {membership.team.name}")

    def perform_destroy(self, instance):
        if instance.user_id == instance.team.owner_id or instance.role == TeamMembership.Role.OWNER:
            raise PermissionDenied("The team owner cannot be removed.")
        instance.delete()


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated, ProjectPermission]
    filterset_fields = ["status", "priority", "team", "owner"]
    search_fields = ["title", "description", "team__name"]
    ordering_fields = ["updated_at", "deadline", "progress", "title"]

    def get_queryset(self):
        return (
            visible_projects(self.request.user)
            .select_related("team", "owner", "owner__profile")
            .prefetch_related("memberships__user")
            .annotate(task_total=Count("tasks", distinct=True), task_done=Count("tasks", filter=Q(tasks__status="done"), distinct=True))
            .order_by("-updated_at")
        )

    def perform_create(self, serializer):
        project = serializer.save(owner=self.request.user)
        log_activity(self.request.user, "created", f"{self.request.user.username} created project {project.title}", project=project, obj=project)

    def perform_update(self, serializer):
        project = serializer.save()
        log_activity(self.request.user, "updated", f"{self.request.user.username} updated project {project.title}", project=project, obj=project)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        project = self.get_object()
        if not can_manage_project(request.user, project):
            raise PermissionDenied("Only project managers can archive or restore a project.")
        if project.is_archived:
            project.status = Project.Status.ACTIVE
            action_name = "restored"
        else:
            project.status = Project.Status.ARCHIVED
            action_name = "archived"
        project.save()
        log_activity(request.user, "archived" if action_name == "archived" else "updated", f"{request.user.username} {action_name} project {project.title}", project=project, obj=project)
        return Response(ProjectSerializer(project, context={"request": request}).data)


class ProjectMembershipViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectMembershipSerializer
    permission_classes = [IsAuthenticated, ProjectMembershipPermission]
    filterset_fields = ["project", "role", "user"]

    def get_queryset(self):
        return ProjectMembership.objects.filter(project__in=visible_projects(self.request.user)).select_related("project", "user", "user__profile")

    def perform_create(self, serializer):
        membership = serializer.save()
        project, user = membership.project, membership.user
        log_activity(self.request.user, "joined", f"{self.request.user.username} added {user.username} to project {project.title}", project=project, obj=project)
        notify(user, f"added you to {project.title}", actor=self.request.user, project=project, url=f"/projects/{project.slug}/")

    def perform_destroy(self, instance):
        if instance.user_id == instance.project.owner_id:
            raise PermissionDenied("The project owner cannot be removed.")
        instance.delete()


class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    permission_classes = [IsAuthenticated, TaskPermission]
    filterset_fields = ["project", "status", "priority", "assignee"]
    search_fields = ["title", "description"]
    ordering_fields = ["updated_at", "created_at", "due_date", "priority"]

    def get_queryset(self):
        return (
            visible_tasks(self.request.user)
            .select_related("project", "assignee", "assignee__profile", "created_by")
            .annotate(comment_count=Count("comments", distinct=True), attachment_count=Count("attachments", distinct=True))
        )

    def perform_create(self, serializer):
        task = serializer.save(created_by=self.request.user)
        log_activity(self.request.user, "created", f"{self.request.user.username} created task “{task.title}”", project=task.project, obj=task)
        if task.assignee and task.assignee_id != self.request.user.id:
            notify(task.assignee, f"assigned you “{task.title}”", actor=self.request.user, project=task.project, url=f"/tasks/{task.pk}/")

    def perform_update(self, serializer):
        instance = serializer.instance
        old_status, old_assignee_id, old_project_id = instance.status, instance.assignee_id, instance.project_id
        task = serializer.save()
        if old_project_id != task.project_id:
            old_project = Project.objects.filter(pk=old_project_id).first()
            if old_project:
                old_project.recalculate_progress()
        log_activity(self.request.user, "updated", f"{self.request.user.username} updated task “{task.title}”", project=task.project, obj=task)
        if task.assignee_id and task.assignee_id != old_assignee_id and task.assignee_id != self.request.user.id:
            notify(task.assignee, f"assigned you “{task.title}”", actor=self.request.user, project=task.project, url=f"/tasks/{task.pk}/")
        if task.status != old_status:
            _notify_status_change(self.request.user, task, old_status)

    def perform_destroy(self, instance):
        project, title = instance.project, instance.title
        instance.delete()
        log_activity(self.request.user, "deleted", f"{self.request.user.username} deleted task “{title}”", project=project)

    @action(detail=True, methods=["get"])
    def comments(self, request, pk=None):
        task = self.get_object()
        page = self.paginate_queryset(task.comments.select_related("author", "author__profile"))
        return self.get_paginated_response(TaskCommentSerializer(page, many=True, context={"request": request}).data)


class TaskCommentViewSet(viewsets.ModelViewSet):
    serializer_class = TaskCommentSerializer
    permission_classes = [IsAuthenticated, TaskCommentPermission]
    filterset_fields = ["task", "author"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return TaskComment.objects.filter(task__in=visible_tasks(self.request.user)).select_related("task", "task__project", "author", "author__profile")

    def perform_create(self, serializer):
        task = serializer.validated_data["task"]
        if not can_view_project(self.request.user, task.project) or task.project.is_archived:
            raise PermissionDenied("You cannot comment on this task.")
        comment = serializer.save(author=self.request.user)
        log_activity(self.request.user, "commented", f"{self.request.user.username} commented on “{task.title}”", project=task.project, obj=task)
        recipients = {task.assignee_id, task.created_by_id} - {None, self.request.user.id}
        for user_id in recipients:
            user = User.objects.filter(pk=user_id).first()
            if user:
                notify(user, f"commented on “{task.title}”", actor=self.request.user, project=task.project, message=comment.body[:180], url=f"/tasks/{task.pk}/#comments", dedupe_minutes=10)

    def perform_update(self, serializer):
        serializer.save(task=serializer.instance.task, author=serializer.instance.author)

    def perform_destroy(self, instance):
        instance.delete()


class TaskAttachmentViewSet(viewsets.ModelViewSet):
    serializer_class = TaskAttachmentSerializer
    permission_classes = [IsAuthenticated, TaskAttachmentPermission]
    parser_classes = [MultiPartParser, FormParser]
    filterset_fields = ["task", "uploaded_by"]
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        return TaskAttachment.objects.filter(task__in=visible_tasks(self.request.user)).select_related("task", "task__project", "uploaded_by")

    def perform_create(self, serializer):
        task = serializer.validated_data["task"]
        if not can_contribute_project(self.request.user, task.project) or task.project.is_archived:
            raise PermissionDenied("You cannot add attachments to this task.")
        attachment = serializer.save(uploaded_by=self.request.user)
        log_activity(self.request.user, "updated", f"{self.request.user.username} attached {attachment.filename} to “{task.title}”", project=task.project, obj=task)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        attachment = self.get_object()
        if not attachment.file or not attachment.file.storage.exists(attachment.file.name):
            return Response({"detail": "File is no longer available."}, status=status.HTTP_404_NOT_FOUND)
        return FileResponse(attachment.file.open("rb"), as_attachment=True, filename=attachment.filename)


class CodeSnippetViewSet(viewsets.ModelViewSet):
    serializer_class = CodeSnippetSerializer
    permission_classes = [IsAuthenticated, SnippetPermission]
    filterset_fields = ["language", "category", "is_public", "owner"]
    search_fields = ["title", "description", "code", "tags"]
    ordering_fields = ["updated_at", "created_at", "title"]

    def get_queryset(self):
        qs = CodeSnippet.objects.select_related("owner", "owner__profile")
        if self.request.user.is_admin:
            return qs
        return qs.filter(Q(is_public=True) | Q(owner=self.request.user)).distinct()

    def perform_create(self, serializer):
        snippet = serializer.save(owner=self.request.user)
        log_activity(self.request.user, "created", f"{self.request.user.username} saved snippet “{snippet.title}”")

    def perform_update(self, serializer):
        snippet = serializer.save()
        log_activity(self.request.user, "updated", f"{self.request.user.username} updated snippet “{snippet.title}”")


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["is_read", "project"]

    def get_queryset(self):
        return self.request.user.notifications.select_related("actor", "project")

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        notification = self.get_object()
        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notification, context={"request": request}).data)


class ActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "action"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        qs = ActivityLog.objects.select_related("user", "project")
        if self.request.user.is_admin:
            return qs
        return qs.filter(Q(project__in=visible_projects(self.request.user)) | Q(project__isnull=True, user=self.request.user)).distinct()


class GitHubRepositoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = GitHubRepositorySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["project", "language", "private"]

    def get_queryset(self):
        return GitHubRepository.objects.filter(project__in=visible_projects(self.request.user)).select_related("project", "linked_by", "linked_by__profile")


class AssistantRequestSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["explain", "task_description", "debug", "summarize_project"])
    code = serializers.CharField(required=False, allow_blank=True, max_length=12000, trim_whitespace=False)
    topic = serializers.CharField(required=False, allow_blank=True, max_length=500)
    language = serializers.CharField(required=False, allow_blank=True, max_length=20)
    project_id = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, attrs):
        action = attrs["action"]
        if action == "explain" and not attrs.get("code", "").strip():
            raise serializers.ValidationError({"code": "Paste some code to explain."})
        if action == "task_description" and not attrs.get("topic", "").strip():
            raise serializers.ValidationError({"topic": "Enter a task title."})
        if action == "debug" and not (attrs.get("topic", "").strip() or attrs.get("code", "").strip()):
            raise serializers.ValidationError({"topic": "Describe the problem or paste the error output."})
        if action == "summarize_project" and not attrs.get("project_id"):
            raise serializers.ValidationError({"project_id": "Select a project to summarize."})
        return attrs


class AssistantAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai"

    def post(self, request):
        serializer = AssistantRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        project = None
        if data.get("project_id"):
            project = visible_projects(request.user).filter(pk=data["project_id"]).first()
            if not project:
                raise ValidationError({"project_id": "Project not found or you do not have access."})
        result = assistant_services.run_assistant(
            data["action"], code=data.get("code", ""), topic=data.get("topic", ""), language=data.get("language", ""), project=project
        )
        return Response({"action": data["action"], **result})
