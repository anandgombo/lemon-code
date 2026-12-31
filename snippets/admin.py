from django.contrib import admin

from .models import CodeSnippet


@admin.register(CodeSnippet)
class CodeSnippetAdmin(admin.ModelAdmin):
    list_display = ["title", "language", "category", "owner", "is_public", "updated_at"]
    list_filter = ["language", "category", "is_public"]
    search_fields = ["title", "description", "tags", "code", "owner__username"]
