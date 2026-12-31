from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.emails import send_team_invitation_email
from core.permissions import can_manage_team, visible_teams
from core.services import log_activity, notify

from .forms import TeamForm, TeamInvitationForm, TeamMemberForm
from .models import Team, TeamInvitation, TeamMembership


@login_required
def team_list(request):
    teams = visible_teams(request.user).annotate(member_count=Count("memberships", distinct=True), project_count=Count("projects", distinct=True))
    return render(request, "teams/team_list.html", {"teams": teams})


@login_required
def team_create(request):
    form = TeamForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            team = form.save(commit=False)
            team.owner = request.user
            team.save()
            TeamMembership.objects.create(team=team, user=request.user, role=TeamMembership.Role.OWNER)
            log_activity(request.user, "created", f"{request.user.username} created team {team.name}")
        messages.success(request, f"Team “{team.name}” created.")
        return redirect("teams:detail", slug=team.slug)
    return render(request, "teams/team_form.html", {"form": form, "page_title": "Create team", "submit_label": "Create team"})


@login_required
def team_detail(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not visible_teams(request.user).filter(pk=team.pk).exists():
        raise PermissionDenied("You do not have access to this team.")
    for invitation in team.invitations.filter(status=TeamInvitation.Status.PENDING):
        invitation.refresh_status()
    members = team.memberships.select_related("user", "user__profile").order_by("role", "user__first_name")
    projects = team.projects.select_related("owner").order_by("-updated_at")
    pending_invites = team.invitations.filter(status=TeamInvitation.Status.PENDING).select_related("invited_by") if can_manage_team(request.user, team) else []
    return render(
        request,
        "teams/team_detail.html",
        {
            "team": team,
            "members": members,
            "projects": projects,
            "pending_invites": pending_invites,
            "can_manage": can_manage_team(request.user, team),
            "member_form": TeamMemberForm(team=team),
            "invite_form": TeamInvitationForm(team=team),
        },
    )


@login_required
def team_edit(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not can_manage_team(request.user, team):
        raise PermissionDenied("Only team owners and admins can edit this team.")
    form = TeamForm(request.POST or None, instance=team)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_activity(request.user, "updated", f"{request.user.username} updated team {team.name}")
        messages.success(request, "Team updated.")
        return redirect("teams:detail", slug=team.slug)
    return render(request, "teams/team_form.html", {"form": form, "team": team, "page_title": "Edit team", "submit_label": "Save changes"})


@login_required
@require_POST
def team_delete(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not (request.user.is_admin or team.owner_id == request.user.id):
        raise PermissionDenied("Only the team owner or an admin can delete a team.")
    name = team.name
    if team.projects.exists():
        messages.error(request, "Move or delete this team's projects before deleting the team.")
        return redirect("teams:detail", slug=team.slug)
    team.delete()
    messages.success(request, f"Team “{name}” deleted.")
    return redirect("teams:list")


@login_required
@require_POST
def add_member(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not can_manage_team(request.user, team):
        raise PermissionDenied("Only team owners and admins can add members.")
    form = TeamMemberForm(request.POST, team=team)
    if form.is_valid():
        user = form.user
        membership = TeamMembership.objects.create(team=team, user=user, role=form.cleaned_data["role"])
        log_activity(request.user, "joined", f"{request.user.username} added {user.username} to team {team.name}")
        notify(user, f"added you to {team.name}", actor=request.user, message="You now have access to this team's projects.", url=reverse("teams:detail", args=[team.slug]))
        messages.success(request, f"{user.display_name} added to the team.")
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect("teams:detail", slug=team.slug)


@login_required
@require_POST
def remove_member(request, slug, membership_id):
    team = get_object_or_404(Team, slug=slug)
    if not can_manage_team(request.user, team):
        raise PermissionDenied("Only team owners and admins can remove members.")
    membership = get_object_or_404(TeamMembership, pk=membership_id, team=team)
    if membership.user_id == team.owner_id or membership.role == TeamMembership.Role.OWNER:
        messages.error(request, "The team owner cannot be removed.")
        return redirect("teams:detail", slug=team.slug)
    if membership.user_id == request.user.id and not request.user.is_admin:
        messages.error(request, "You cannot remove yourself; ask the team owner instead.")
        return redirect("teams:detail", slug=team.slug)
    username = membership.user.username
    membership.delete()
    log_activity(request.user, "updated", f"{request.user.username} removed {username} from team {team.name}")
    messages.success(request, f"{username} removed from the team.")
    return redirect("teams:detail", slug=team.slug)


@login_required
@require_POST
def invite_member(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not can_manage_team(request.user, team):
        raise PermissionDenied("Only team owners and admins can invite members.")
    form = TeamInvitationForm(request.POST, team=team)
    if form.is_valid():
        invitation = TeamInvitation.objects.create(team=team, email=form.cleaned_data["email"], role=form.cleaned_data["role"], invited_by=request.user)
        accept_url = send_team_invitation_email(request, invitation)
        log_activity(request.user, "invited", f"{request.user.username} invited {invitation.email} to team {team.name}")
        message = f"Invitation sent to {invitation.email}."
        if settings.DEBUG:
            message += f" Development link: {accept_url}"
        messages.success(request, message)
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect("teams:detail", slug=team.slug)


@login_required
@require_POST
def revoke_invitation(request, slug, invitation_id):
    team = get_object_or_404(Team, slug=slug)
    if not can_manage_team(request.user, team):
        raise PermissionDenied("Only team owners and admins can revoke invitations.")
    invitation = get_object_or_404(TeamInvitation, pk=invitation_id, team=team, status=TeamInvitation.Status.PENDING)
    invitation.status = TeamInvitation.Status.REVOKED
    invitation.save(update_fields=["status"])
    messages.success(request, "Invitation revoked.")
    return redirect("teams:detail", slug=team.slug)


@login_required
def accept_invitation(request, token):
    invitation = get_object_or_404(TeamInvitation.objects.select_related("team", "invited_by"), token=token)
    invitation.refresh_status()
    if invitation.status == TeamInvitation.Status.EXPIRED:
        messages.error(request, "This invitation has expired. Ask a team admin for a new one.")
        return redirect("teams:list")
    if invitation.status != TeamInvitation.Status.PENDING:
        messages.error(request, "This invitation is no longer valid.")
        return redirect("teams:list")
    if invitation.email.lower() != request.user.email.lower() and not request.user.is_admin:
        messages.error(request, f"This invitation was sent to {invitation.email}. Sign in with that account to accept it.")
        return redirect("teams:list")
    with transaction.atomic():
        TeamMembership.objects.get_or_create(team=invitation.team, user=request.user, defaults={"role": invitation.role})
        invitation.status = TeamInvitation.Status.ACCEPTED
        invitation.accepted_at = timezone.now()
        invitation.save(update_fields=["status", "accepted_at"])
        log_activity(request.user, "joined", f"{request.user.username} joined team {invitation.team.name} via invitation")
        notify(invitation.invited_by, f"{request.user.username} accepted your invitation to {invitation.team.name}", actor=request.user, message="The team has a new member.", url=reverse("teams:detail", args=[invitation.team.slug]))
    messages.success(request, f"Welcome to {invitation.team.name}!")
    return redirect("teams:detail", slug=invitation.team.slug)
