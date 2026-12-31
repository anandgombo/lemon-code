from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User, UserProfile


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ["username", "email", "first_name", "last_name", "role", "email_verified", "is_staff", "is_active"]
    list_filter = ["role", "email_verified", "is_staff", "is_active", "is_superuser"]
    search_fields = ["username", "email", "first_name", "last_name"]
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Lemon Code", {"fields": ("role", "email_verified")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Lemon Code", {"fields": ("email", "role")}),
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "job_title", "location", "github_username"]
    search_fields = ["user__username", "user__email", "job_title", "github_username"]
