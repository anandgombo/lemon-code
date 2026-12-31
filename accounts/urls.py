from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("signup/", views.SignupView.as_view(), name="signup"),
    path("login/", views.LemonLoginView.as_view(), name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("verify-email/sent/", views.VerifyEmailSentView.as_view(), name="verify_email_sent"),
    path("verify-email/resend/", views.resend_verification, name="resend_verification"),
    path("verify-email/<uidb64>/<token>/", views.verify_email, name="verify_email"),
    path("profile/", views.profile_view, name="profile"),
    path("password-reset/", views.LemonPasswordResetView.as_view(), name="password_reset"),
    path("password-reset/sent/", views.LemonPasswordResetDoneView.as_view(), name="password_reset_done"),
    path("password-reset/<uidb64>/<token>/", views.LemonPasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("password-reset/complete/", views.LemonPasswordResetCompleteView.as_view(), name="password_reset_complete"),
]
