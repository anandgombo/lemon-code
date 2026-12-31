from django.conf import settings
from django.db import models
from django.urls import reverse
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound


class CodeSnippet(models.Model):
    class Language(models.TextChoices):
        PYTHON = "python", "Python"
        DJANGO = "django", "Django"
        JAVASCRIPT = "javascript", "JavaScript"
        SQL = "sql", "SQL"
        HTML = "html", "HTML"
        CSS = "css", "CSS"
        BASH = "bash", "Bash"

    class Category(models.TextChoices):
        AUTHENTICATION = "authentication", "Authentication"
        DATABASE = "database", "Database"
        FRONTEND = "frontend", "Frontend"
        API = "api", "API"
        DEVOPS = "devops", "DevOps"
        UTILITY = "utility", "Utility"
        OTHER = "other", "Other"

    title = models.CharField(max_length=180)
    description = models.TextField(max_length=800, blank=True)
    language = models.CharField(max_length=20, choices=Language.choices, default=Language.PYTHON, db_index=True)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.UTILITY, db_index=True)
    code = models.TextField(max_length=20000)
    tags = models.CharField(max_length=200, blank=True, help_text="Comma-separated tags, e.g. auth, jwt, api")
    is_public = models.BooleanField(default=False, db_index=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="snippets")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["owner", "is_public"]), models.Index(fields=["language", "category"])]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("snippets:detail", args=[self.pk])

    @property
    def tag_list(self):
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]

    def rendered_code(self) -> str:
        lexer_name = "html" if self.language == "django" else self.language
        try:
            lexer = get_lexer_by_name(lexer_name, stripnl=False)
        except ClassNotFound:
            lexer = get_lexer_by_name("text")
        formatter = HtmlFormatter(nowrap=True, cssclass="highlight")
        return highlight(self.code, lexer, formatter)
