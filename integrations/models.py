from django.conf import settings
from django.db import models


class GitHubRepository(models.Model):
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="github_repositories")
    linked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="linked_repositories")
    repo_id = models.BigIntegerField()
    name = models.CharField(max_length=200)
    full_name = models.CharField(max_length=300, db_index=True)
    html_url = models.URLField(max_length=500)
    description = models.TextField(max_length=800, blank=True)
    default_branch = models.CharField(max_length=120, blank=True)
    private = models.BooleanField(default=False)
    language = models.CharField(max_length=80, blank=True)
    stargazers_count = models.PositiveIntegerField(default=0)
    forks_count = models.PositiveIntegerField(default=0)
    open_issues_count = models.PositiveIntegerField(default=0)
    branches = models.JSONField(default=list, blank=True)
    recent_commits = models.JSONField(default=list, blank=True)
    last_committed_at = models.DateTimeField(null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]
        constraints = [models.UniqueConstraint(fields=["project", "repo_id"], name="unique_project_repo")]

    def __str__(self):
        return self.full_name
