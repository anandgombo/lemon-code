from rest_framework.permissions import SAFE_METHODS, BasePermission

from core.permissions import (
    can_contribute_project,
    can_delete_project,
    can_manage_project,
    can_manage_team,
    can_view_project,
    can_view_snippet,
)


class TeamPermission(BasePermission):
    def has_permission(self, request, view):
        if view.action == "create":
            return request.user.is_authenticated and request.user.is_manager
        return request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        return can_manage_team(request.user, obj)


class TeamMembershipPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        return can_manage_team(request.user, obj.team)


class ProjectPermission(BasePermission):
    def has_permission(self, request, view):
        if view.action == "create":
            return request.user.is_authenticated and request.user.is_manager
        return request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return can_view_project(request.user, obj)
        if request.method == "DELETE":
            return can_delete_project(request.user, obj)
        return can_manage_project(request.user, obj)


class ProjectMembershipPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        return can_manage_project(request.user, obj.project)


class TaskPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        return can_contribute_project(request.user, obj.project) and not obj.project.is_archived


class TaskCommentPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        if request.method == "DELETE":
            return obj.author_id == request.user.id or can_manage_project(request.user, obj.task.project)
        return obj.author_id == request.user.id


class TaskAttachmentPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        if request.method == "DELETE":
            return obj.uploaded_by_id == request.user.id or can_manage_project(request.user, obj.task.project)
        return can_contribute_project(request.user, obj.task.project)


class SnippetPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return can_view_snippet(request.user, obj)
        return request.user.is_admin or obj.owner_id == request.user.id
