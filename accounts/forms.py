from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from core.forms import StyledFormMixin

from .models import User, UserProfile


class SignupForm(StyledFormMixin, forms.ModelForm):
    role = forms.ChoiceField(
        choices=[(User.Role.DEVELOPER, "Developer"), (User.Role.MANAGER, "Project Manager")],
        help_text="Admins are created by an existing administrator.",
    )
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput, help_text="At least 8 characters; avoid common passwords.")
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput)
    terms = forms.BooleanField(label="I agree to use this workspace responsibly.", required=True)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "email", "role"]
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name", "placeholder": "Anand"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name", "placeholder": "Jaiswal"}),
            "username": forms.TextInput(attrs={"autocomplete": "username", "placeholder": "anand"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "you@example.com"}),
        }

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("That username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with that email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two passwords do not match.")
        if p1:
            try:
                validate_password(p1, self.instance)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        user.email_verified = False
        if commit:
            user.save()
        return user


class LoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(label="Email or username", widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username", "placeholder": "you@example.com"}))
    password = forms.CharField(label="Password", widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))


class ResendVerificationForm(StyledFormMixin, forms.Form):
    email = forms.EmailField(label="Account email", widget=forms.EmailInput(attrs={"placeholder": "you@example.com"}))


class AccountDetailsForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]
        widgets = {"email": forms.EmailInput(attrs={"autocomplete": "email"})}

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.exclude(pk=self.instance.pk).filter(email__iexact=email).exists():
            raise ValidationError("That email is already in use.")
        return email


class ProfileForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ["avatar", "job_title", "location", "website", "github_username", "bio"]
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 4, "placeholder": "A short introduction for your team..."}),
            "job_title": forms.TextInput(attrs={"placeholder": "Backend Engineer"}),
            "location": forms.TextInput(attrs={"placeholder": "Mumbai, India"}),
            "website": forms.URLInput(attrs={"placeholder": "https://your-site.dev"}),
            "github_username": forms.TextInput(attrs={"placeholder": "octocat"}),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and getattr(avatar, "size", 0) > 2 * 1024 * 1024:
            raise ValidationError("Avatar images must be 2 MB or smaller.")
        return avatar

    def clean_github_username(self):
        value = self.cleaned_data.get("github_username", "").strip().lstrip("@")
        if value and not all(c.isalnum() or c == "-" for c in value):
            raise ValidationError("Enter a valid GitHub username.")
        return value


class StyledPasswordResetForm(StyledFormMixin, PasswordResetForm):
    pass


class StyledSetPasswordForm(StyledFormMixin, SetPasswordForm):
    pass
