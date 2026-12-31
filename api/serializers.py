from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import serializers

from core.permissions import (
    assignable_users,
    can_contribute_project,
    can_manage_project,
    can_manage_team,
)
from integrations.models import GitHubRepository
from projects.models import ActivityLog, Notification, Project, ProjectMembership
from snippets.models import CodeSnippet
from tasks.models import Task, TaskAttachment, TaskComment
from teams.models import Team, TeamMembership

User = get_user_model()


class UserDirectorySerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "display_name", "first_name", "last_name", "role", "avatar_url"]
        read_only_fields = fields

    def get_avatar_url(self, obj):
        try:
            profile = obj.profile
        except Exception:
            return None
        if profile.avatar:
            request = self.context.get("request")
            return request.build_absolute_uri(profile.avatar.url) if request else profile.avatar.url
        return None


class CurrentUserSerializer(UserDirectorySerializer):
    email = serializers.EmailField(read_only=True)
    email_verified = serializers.BooleanField(read_only=True)
    is_admin = serializers.BooleanField(read_only=True)
    is_manager = serializers.BooleanField(read_only=True)

    class Meta(UserDirectorySerializer.Meta):
        fields = UserDirectorySerializer.Meta.fields + ["email", "email_verified", "is_admin", "is_manager"]


class TeamMembershipSerializer(serializers.ModelSerializer):
    user_detail = UserDirectorySerializer(source="user", read_only=True)

    class Meta:
        model = TeamMembership
        fields = ["id", "team", "user", "user_detail", "role", "joined_at"]
        read_only_fields = ["id", "user_detail", "joined_at"]

    def validate(self, attrs):
        request = self.context["request"]
        team = attrs.get("team", getattr(self.instance, "team", None))
        user = attrs.get("user", getattr(self.instance, "user", None))
        if not team or not can_manage_team(request.user, team):
            raise serializers.ValidationError({"team": "You do not have permission to manage this team."})
        if attrs.get("role") == TeamMembership.Role.OWNER:
            raise serializers.ValidationError({"role": "The owner role belongs to the team creator only."})
        if user and team.owner_id == user.id:
            raise serializers.ValidationError({"user": "The team owner is already a member."})
        exists = TeamMembership.objects.filter(team=team, user=user)
        if self.instance:
            exists = exists.exclude(pk=self.instance.pk)
        if user and exists.exists():
            raise serializers.ValidationError({"user": "This user is already a member of the team."})
        return attrs


class TeamSerializer(serializers.ModelSerializer):
    owner_detail = UserDirectorySerializer(source="owner", read_only=True)
    memberships = TeamMembershipSerializer(many=True, read_only=True)
    member_count = serializers.IntegerField(read_only=True)
    project_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Team
        fields = ["id", "name", "slug", "description", "owner", "owner_detail", "memberships", "member_count", "project_count", "created_at", "updated_at"]
        read_only_fields = ["id", "slug", "owner", "owner_detail", "memberships", "member_count", "project_count", "created_at", "updated_at"]


class ProjectMembershipSerializer(serializers.ModelSerializer):
    user_detail = UserDirectorySerializer(source="user", read_only=True)

    class Meta:
        model = ProjectMembership
        fields = ["id", "project", "user", "user_detail", "role", "joined_at"]
        read_only_fields = ["id", "user_detail", "joined_at"]

    def validate(self, attrs):
        request = self.context["request"]
        project = attrs.get("project", getattr(self.instance, "project", None))
        user = attrs.get("user", getattr(self.instance, "user", None))
        if not project or not can_manage_project(request.user, project):
            raise serializers.ValidationError({"project": "You do not have permission to manage this project."})
        if user and project.owner_id == user.id:
            raise serializers.ValidationError({"user": "The project owner already has full access."})
        exists = ProjectMembership.objects.filter(project=project, user=user)
        if self.instance:
            exists = exists.exclude(pk=self.instance.pk)
        if user and exists.exists():
            raise serializers.ValidationError({"user": "This user is already a project member."})
        return attrs


class ProjectSerializer(serializers.ModelSerializer):
    owner_detail = UserDirectorySerializer(source="owner", read_only=True)
    team_name = serializers.CharField(source="team.name", read_only=True, default=None)
    is_archived = serializers.BooleanField(read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    memberships = ProjectMembershipSerializer(many=True, read_only=True)
    task_total = serializers.IntegerField(read_only=True)
    task_done = serializers.IntegerField(read_only=True)

    class Meta:
        model = Project
        fields = [
            "id", "title", "slug", "description", "team", "team_name", "owner", "owner_detail", "status", "priority",
            "start_date", "deadline", "progress", "is_archived", "is_overdue", "memberships", "task_total", "task_done",
            "archived_at", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "owner", "owner_detail", "progress", "is_archived", "is_overdue", "memberships", "task_total", "task_done", "archived_at", "created_at", "updated_at"]

    def validate_status(self, value):
        if value == Project.Status.ARCHIVED and not (self.instance and self.instance.status == Project.Status.ARCHIVED):
            raise serializers.ValidationError("Use the archive action to archive a project.")
        return value

    def validate_team(self, team):
        if team is None:
            return team
        request = self.context["request"]
        if self.instance and self.instance.team_id == team.id:
            return team
        if not (request.user.is_admin or can_manage_team(request.user, team)):
            raise serializers.ValidationError("You can only link projects to teams you manage.")
        return team

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        deadline = attrs.get("deadline", getattr(self.instance, "deadline", None))
        if start and deadline and deadline < start:
            raise serializers.ValidationError({"deadline": "Deadline must be on or after the start date."})
        return attrs


class TaskCommentSerializer(serializers.ModelSerializer):
    author_detail = UserDirectorySerializer(source="author", read_only=True)

    class Meta:
        model = TaskComment
        fields = ["id", "task", "author", "author_detail", "body", "created_at", "updated_at"]
        read_only_fields = ["id", "author", "author_detail", "created_at", "updated_at"]

    def validate_body(self, value):
        if not value.strip():
            raise serializers.ValidationError("Write a comment before posting.")
        return value.strip()


class TaskAttachmentSerializer(serializers.ModelSerializer):
    uploaded_by_detail = UserDirectorySerializer(source="uploaded_by", read_only=True)
    filename = serializers.CharField(read_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = TaskAttachment
        fields = ["id", "task", "uploaded_by", "uploaded_by_detail", "file", "filename", "download_url", "uploaded_at"]
        read_only_fields = ["id", "uploaded_by", "uploaded_by_detail", "filename", "download_url", "uploaded_at"]
        extra_kwargs = {"file": {"write_only": True}}

    def get_download_url(self, obj):
        request = self.context.get("request")
        path = reverse("api:attachment-download", args=[obj.pk])
        return request.build_absolute_uri(path) if request else path

    def validate_file(self, value):
        from django.conf import settings

        if value.size > settings.MAX_ATTACHMENT_SIZE:
            raise serializers.ValidationError("File is too large.")
        ext = value.name.rsplit(".", 1)[-1].lower() if "." in value.name else ""
        if ext not in settings.ALLOWED_ATTACHMENT_EXTENSIONS:
            raise serializers.ValidationError("This file type is not allowed.")
        return value


class TaskSerializer(serializers.ModelSerializer):
    project_title = serializers.CharField(source="project.title", read_only=True)
    assignee_detail = UserDirectorySerializer(source="assignee", read_only=True)
    created_by_detail = UserDirectorySerializer(source="created_by", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    comment_count = serializers.IntegerField(read_only=True)
    attachment_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Task
        fields = [
            "id", "project", "project_title", "title", "description", "status", "priority", "assignee", "assignee_detail",
            "created_by", "created_by_detail", "due_date", "completed_at", "is_overdue", "comment_count", "attachment_count",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "project_title", "created_by", "created_by_detail", "completed_at", "is_overdue", "comment_count", "attachment_count", "created_at", "updated_at"]

    def validate_project(self, project):
        request = self.context["request"]
        if self.instance and project.pk == self.instance.project_id:
            return project
        if not can_contribute_project(request.user, project) or project.is_archived:
            raise serializers.ValidationError("You cannot add tasks to this project.")
        return project

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        assignee = attrs.get("assignee", getattr(self.instance, "assignee", None))
        request = self.context["request"]
        if self.instance and project and project.pk == self.instance.project_id and not can_contribute_project(request.user, project):
            raise serializers.ValidationError("You do not have permission to edit this task.")
        if assignee and project and not assignable_users(project).filter(pk=assignee.pk).exists():
            raise serializers.ValidationError({"assignee": "Assignee must be a project member, team member, or the owner."})
        return attrs


class CodeSnippetSerializer(serializers.ModelSerializer):
    owner_detail = UserDirectorySerializer(source="owner", read_only=True)
    tag_list = serializers.ListField(read_only=True)
    highlighted_code = serializers.SerializerMethodField()

    class Meta:
        model = CodeSnippet
        fields = ["id", "title", "description", "language", "category", "tags", "code", "highlighted_code", "is_public", "owner", "owner_detail", "tag_list", "created_at", "updated_at"]
        read_only_fields = ["id", "owner", "owner_detail", "highlighted_code", "tag_list", "created_at", "updated_at"]

    def get_highlighted_code(self, obj):
        from django.utils.html import strip_tags

        return strip_tags(obj.rendered_code())

    def validate_code(self, value):
        if not value.strip():
            raise serializers.ValidationError("Add some code to save this snippet.")
        return value


class NotificationSerializer(serializers.ModelSerializer):
    actor_detail = UserDirectorySerializer(source="actor", read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "actor", "actor_detail", "project", "verb", "message", "url", "is_read", "created_at"]
        read_only_fields = ["id", "actor", "actor_detail", "project", "verb", "message", "url", "created_at"]


class ActivityLogSerializer(serializers.ModelSerializer):
    user_detail = UserDirectorySerializer(source="user", read_only=True)
    project_title = serializers.CharField(source="project.title", read_only=True, default=None)

    class Meta:
        model = ActivityLog
        fields = ["id", "user", "user_detail", "project", "project_title", "action", "description", "metadata", "created_at"]
        read_only_fields = fields


class GitHubRepositorySerializer(serializers.ModelSerializer):
    project_title = serializers.CharField(source="project.title", read_only=True)
    linked_by_detail = UserDirectorySerializer(source="linked_by", read_only=True)

    class Meta:
        model = GitHubRepository
        fields = [
            "id", "project", "project_title", "repo_id", "name", "full_name", "html_url", "description", "default_branch",
            "private", "language", "stargazers_count", "forks_count", "open_issues_count", "branches", "recent_commits",
            "last_committed_at", "last_synced_at", "linked_by", "linked_by_detail", "created_at", "updated_at",
        ]
        read_only_fields = fields
