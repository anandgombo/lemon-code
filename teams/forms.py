from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from core.forms import StyledFormMixin

from .models import Team, TeamInvitation, TeamMembership

User = get_user_model()

MANAGE_ROLES = [(TeamMembership.Role.MEMBER, "Member"), (TeamMembership.Role.ADMIN, "Admin")]


class TeamForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Team
        fields = ["name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4, "placeholder": "What is this team building?"})}


class TeamMemberForm(StyledFormMixin, forms.Form):
    identifier = forms.CharField(label="Username or email", help_text="The person must already have a Lemon Code account.")
    role = forms.ChoiceField(choices=MANAGE_ROLES, initial=TeamMembership.Role.MEMBER)

    def __init__(self, *args, team, **kwargs):
        super().__init__(*args, **kwargs)
        self.team = team

    def clean_identifier(self):
        value = self.cleaned_data["identifier"].strip()
        user = User.objects.filter(username__iexact=value).first() or User.objects.filter(email__iexact=value).first()
        if not user or not user.is_active:
            raise ValidationError("No active Lemon Code account matches that username or email.")
        if self.team.memberships.filter(user=user).exists():
            raise ValidationError("This person is already a member of the team.")
        self.user = user
        return value


class TeamInvitationForm(StyledFormMixin, forms.Form):
    email = forms.EmailField(label="Email address")
    role = forms.ChoiceField(choices=MANAGE_ROLES, initial=TeamMembership.Role.MEMBER)

    def __init__(self, *args, team, **kwargs):
        super().__init__(*args, **kwargs)
        self.team = team

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if self.team.memberships.filter(user__email__iexact=email).exists():
            raise ValidationError("That person is already on this team.")
        if self.team.invitations.filter(email__iexact=email, status=TeamInvitation.Status.PENDING).exists():
            raise ValidationError("There is already a pending invitation for that email.")
        return email
