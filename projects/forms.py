from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import Q

from core.forms import StyledFormMixin
from core.permissions import visible_teams
from teams.models import Team

from .models import Project, ProjectMembership

User = get_user_model()

MEMBER_ROLES = [
    (ProjectMembership.Role.MANAGER, "Manager"),
    (ProjectMembership.Role.DEVELOPER, "Developer"),
    (ProjectMembership.Role.VIEWER, "Viewer"),
]


class ProjectForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Project
        fields = ["title", "description", "team", "status", "priority", "start_date", "deadline"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5, "placeholder": "Goals, scope, and what success looks like..."}),
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "deadline": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = [c for c in Project.Status.choices if c[0] != Project.Status.ARCHIVED]
        if user.is_admin:
            self.fields["team"].queryset = Team.objects.all()
        else:
            self.fields["team"].queryset = visible_teams(user).filter(
                Q(owner=user) | Q(memberships__user=user, memberships__role__in=["owner", "admin"])
            ).distinct()
        self.fields["team"].empty_label = "No team (invite-only members)"
        self.fields["team"].required = False

    def clean(self):
        cleaned = super().clean()
        start, deadline = cleaned.get("start_date"), cleaned.get("deadline")
        if start and deadline and deadline < start:
            self.add_error("deadline", "Deadline must be on or after the start date.")
        return cleaned


class ProjectFilterForm(forms.Form):
    q = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Search projects..."}))
    status = forms.ChoiceField(required=False, choices=[("", "All statuses")] + list(Project.Status.choices), widget=forms.Select(attrs={"class": "form-select"}))
    priority = forms.ChoiceField(required=False, choices=[("", "All priorities")] + list(Project.Priority.choices), widget=forms.Select(attrs={"class": "form-select"}))
    sort = forms.ChoiceField(
        required=False,
        choices=[("-updated_at", "Recently updated"), ("deadline", "Deadline"), ("title", "Title A–Z"), ("-progress", "Most complete")],
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class ProjectMemberForm(StyledFormMixin, forms.Form):
    identifier = forms.CharField(label="Username or email")
    role = forms.ChoiceField(choices=MEMBER_ROLES, initial=ProjectMembership.Role.DEVELOPER)

    def __init__(self, *args, project, **kwargs):
        super().__init__(*args, **kwargs)
        self.project = project

    def clean_identifier(self):
        value = self.cleaned_data["identifier"].strip()
        user = User.objects.filter(username__iexact=value).first() or User.objects.filter(email__iexact=value).first()
        if not user or not user.is_active:
            raise ValidationError("No active Lemon Code account matches that username or email.")
        if self.project.memberships.filter(user=user).exists():
            raise ValidationError("This person is already a project member.")
        if user.pk == self.project.owner_id:
            raise ValidationError("The project owner already has full access.")
        self.user = user
        return value
