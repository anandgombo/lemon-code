from django.contrib import admin

from .models import GitHubRepository


@admin.register(GitHubRepository)
class GitHubRepositoryAdmin(admin.ModelAdmin):
    list_display = ["full_name", "project", "default_branch", "language", "private", "last_synced_at"]
    list_filter = ["language", "private"]
    search_fields = ["full_name", "description", "project__title"]
