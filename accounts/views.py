from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import (
    LoginView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views import View
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from core.services import log_activity

from .emails import send_verification_email
from .forms import (
    AccountDetailsForm,
    LoginForm,
    ProfileForm,
    ResendVerificationForm,
    SignupForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)
from .tokens import email_verification_token

User = get_user_model()


class SignupView(View):
    template_name = "accounts/signup.html"

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("core:dashboard")
        return render(request, self.template_name, {"form": SignupForm()})

    def post(self, request):
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            url = send_verification_email(request, user)
            request.session["pending_verification_email"] = user.email
            if settings.DEBUG:
                request.session["dev_verification_url"] = url
            log_activity(user, "created", f"{user.username} created a Lemon Code account")
            messages.success(request, "Account created. Check your email to verify your address.")
            return redirect("accounts:verify_email_sent")
        return render(request, self.template_name, {"form": form})


class LemonLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        if not self.request.user.email_verified:
            messages.warning(self.request, "Your email is not verified yet. Some collaboration features may be limited.")
        return response


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("core:home")


def verify_email(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and email_verification_token.check_token(user, token):
        if not user.email_verified:
            user.email_verified = True
            user.save(update_fields=["email_verified"])
            request.session.pop("pending_verification_email", None)
            request.session.pop("dev_verification_url", None)
            log_activity(user, "updated", f"{user.username} verified their email address")
            messages.success(request, "Email verified. You can now sign in and start collaborating.")
        else:
            messages.info(request, "This email is already verified.")
        return redirect("core:dashboard" if request.user.is_authenticated else "accounts:login")

    return render(request, "accounts/verify_email_failed.html", {"resend_form": ResendVerificationForm()})


class VerifyEmailSentView(View):
    template_name = "accounts/verify_email_sent.html"

    def get(self, request):
        return render(
            request,
            self.template_name,
            {
                "email": request.session.get("pending_verification_email", ""),
                "dev_verification_url": request.session.get("dev_verification_url") if settings.DEBUG else "",
            },
        )


def resend_verification(request):
    form = ResendVerificationForm(request.POST or None)
    dev_url = ""
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True, email_verified=False).first()
        if user:
            dev_url = send_verification_email(request, user)
            if settings.DEBUG:
                request.session["dev_verification_url"] = dev_url
                request.session["pending_verification_email"] = user.email
        messages.success(request, "If an unverified account exists for that email, a new verification link has been sent.")
        if dev_url:
            return redirect("accounts:verify_email_sent")
        form = ResendVerificationForm()
    return render(request, "accounts/resend_verification.html", {"form": form})


@login_required
def profile_view(request):
    profile, _ = request.user.profile.__class__.objects.get_or_create(user=request.user)
    if request.method == "POST":
        if "account_form" in request.POST:
            account_form = AccountDetailsForm(request.POST, instance=request.user)
            profile_form = ProfileForm(instance=profile)
            if account_form.is_valid():
                old_email = request.user.email
                user = account_form.save(commit=False)
                if user.email != old_email:
                    user.email_verified = False
                user.save()
                messages.success(request, "Account details updated.")
                return redirect("accounts:profile")
        else:
            account_form = AccountDetailsForm(instance=request.user)
            profile_form = ProfileForm(request.POST, request.FILES, instance=profile)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, "Profile updated.")
                return redirect("accounts:profile")
    else:
        account_form = AccountDetailsForm(instance=request.user)
        profile_form = ProfileForm(instance=profile)
    return render(request, "accounts/profile.html", {"account_form": account_form, "profile_form": profile_form, "profile": profile})


class LemonPasswordResetView(PasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/emails/password_reset.txt"
    html_email_template_name = "accounts/emails/password_reset.html"
    subject_template_name = "accounts/emails/password_reset_subject.txt"
    form_class = StyledPasswordResetForm
    success_url = reverse_lazy("accounts:password_reset_done")


class LemonPasswordResetDoneView(PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class LemonPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")


class LemonPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"
