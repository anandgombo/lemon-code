from django.contrib import admin

from .models import Team, TeamInvitation, TeamMembership


class TeamMembershipInline(admin.TabularInline):
    model = TeamMembership
    extra = 0


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "created_at", "updated_at"]
    search_fields = ["name", "description", "owner__username"]
    inlines = [TeamMembershipInline]


@admin.register(TeamInvitation)
class TeamInvitationAdmin(admin.ModelAdmin):
    list_display = ["email", "team", "role", "status", "invited_by", "expires_at"]
    list_filter = ["status", "role"]
    search_fields = ["email", "team__name"]


admin.site.register(TeamMembership)
