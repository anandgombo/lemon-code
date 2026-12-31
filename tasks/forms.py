import os

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from core.forms import StyledFormMixin
from core.permissions import assignable_users, can_contribute_project
from projects.models import Project

from .models import Task, TaskComment

User = get_user_model()


class TaskForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Task
        fields = ["project", "title", "description", "status", "priority", "assignee", "due_date"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6, "placeholder": "Context, acceptance criteria, useful links..."}),
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "title": forms.TextInput(attrs={"placeholder": "e.g. Add CSV export to reports"}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["project"].queryset = Project.objects.filter(pk__in=[p.pk for p in Project.objects.all() if can_contribute_project(user, p)]).order_by("title")
        self.fields["assignee"].queryset = User.objects.filter(is_active=True).order_by("first_name", "username")
        self.fields["assignee"].empty_label = "Unassigned"
        self.fields["assignee"].required = False
        self.fields["description"].required = False

    def clean(self):
        cleaned = super().clean()
        project = cleaned.get("project")
        assignee = cleaned.get("assignee")
        if project and assignee and not assignable_users(project).filter(pk=assignee.pk).exists():
            self.add_error("assignee", "Choose someone who is the owner, a project member, or on the project's team.")
        if self.instance.pk and project and project.pk != self.instance.project_id and not can_contribute_project(self.user, project):
            self.add_error("project", "You cannot move this task to that project.")
        return cleaned


class TaskFilterForm(forms.Form):
    q = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Search tasks..."}))
    project = forms.ModelChoiceField(required=False, queryset=Project.objects.none(), empty_label="All projects", widget=forms.Select(attrs={"class": "form-select"}))
    status = forms.ChoiceField(required=False, choices=[("", "All statuses")] + list(Task.Status.choices), widget=forms.Select(attrs={"class": "form-select"}))
    priority = forms.ChoiceField(required=False, choices=[("", "All priorities")] + list(Task.Priority.choices), widget=forms.Select(attrs={"class": "form-select"}))
    assignee = forms.ModelChoiceField(required=False, queryset=User.objects.none(), empty_label="Anyone", widget=forms.Select(attrs={"class": "form-select"}))
    overdue = forms.BooleanField(required=False, label="Overdue only", widget=forms.CheckboxInput(attrs={"class": "form-check-input"}))

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        from core.permissions import visible_projects, visible_tasks

        projects = visible_projects(user)
        self.fields["project"].queryset = projects.order_by("title")
        self.fields["assignee"].queryset = User.objects.filter(assigned_tasks__in=visible_tasks(user)).distinct().order_by("first_name", "username")


class TaskCommentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = TaskComment
        fields = ["body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 3, "placeholder": "Share an update, ask a question, or link a decision...", "maxlength": 3000})}

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if not body:
            raise ValidationError("Write a comment before posting.")
        return body


class AttachmentForm(StyledFormMixin, forms.Form):
    file = forms.FileField(label="Attach a file", widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.png,.jpg,.jpeg,.gif,.webp,.txt,.md,.csv,.json,.zip,.doc,.docx,.xls,.xlsx,.py,.js,.sql,.html,.css"}))

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if uploaded.size > settings.MAX_ATTACHMENT_SIZE:
            limit_mb = settings.MAX_ATTACHMENT_SIZE // (1024 * 1024)
            raise ValidationError(f"Files must be {limit_mb} MB or smaller.")
        ext = os.path.splitext(uploaded.name)[1].lower().lstrip(".")
        if ext not in settings.ALLOWED_ATTACHMENT_EXTENSIONS:
            raise ValidationError("This file type is not allowed.")
        return uploaded
