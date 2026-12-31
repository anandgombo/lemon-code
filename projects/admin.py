from django.contrib import admin

from .models import ActivityLog, Notification, Project, ProjectMembership


class ProjectMembershipInline(admin.TabularInline):
    model = ProjectMembership
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ["title", "status", "priority", "owner", "team", "progress", "deadline", "is_archived"]
    list_filter = ["status", "priority", "team"]
    search_fields = ["title", "description", "owner__username"]
    inlines = [ProjectMembershipInline]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["recipient", "verb", "project", "is_read", "created_at"]
    list_filter = ["is_read"]
    search_fields = ["recipient__username", "verb", "message"]


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ["user", "action", "project", "description", "created_at"]
    list_filter = ["action"]
    search_fields = ["description", "user__username"]

    def has_change_permission(self, request, obj=None):
        return False


admin.site.register(ProjectMembership)
