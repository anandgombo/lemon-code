from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.services import log_activity

from .forms import CodeSnippetForm, SnippetFilterForm
from .models import CodeSnippet


def _visible_snippets(user):
    if user.is_admin:
        return CodeSnippet.objects.all()
    return CodeSnippet.objects.filter(Q(is_public=True) | Q(owner=user)).distinct()


@login_required
def snippet_list(request):
    form = SnippetFilterForm(request.GET or None)
    snippets = _visible_snippets(request.user).select_related("owner")
    if form.is_valid():
        data = form.cleaned_data
        if data.get("q"):
            q = data["q"]
            snippets = snippets.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(tags__icontains=q) | Q(code__icontains=q))
        if data.get("language"):
            snippets = snippets.filter(language=data["language"])
        if data.get("category"):
            snippets = snippets.filter(category=data["category"])
        scope = data.get("scope")
        if scope == "mine":
            snippets = snippets.filter(owner=request.user)
        elif scope == "public":
            snippets = snippets.filter(is_public=True)
        elif scope == "private":
            snippets = snippets.filter(owner=request.user, is_public=False)
    page = Paginator(snippets.order_by("-updated_at"), 9).get_page(request.GET.get("page"))
    return render(request, "snippets/snippet_list.html", {"page_obj": page, "snippets": page.object_list, "form": form})


@login_required
def snippet_detail(request, pk):
    snippet = get_object_or_404(_visible_snippets(request.user).select_related("owner"), pk=pk)
    return render(request, "snippets/snippet_detail.html", {"snippet": snippet, "can_edit": request.user.is_admin or snippet.owner_id == request.user.id})


@login_required
def snippet_create(request):
    form = CodeSnippetForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        snippet = form.save(commit=False)
        snippet.owner = request.user
        snippet.save()
        log_activity(request.user, "created", f"{request.user.username} saved {snippet.get_language_display()} snippet “{snippet.title}”")
        messages.success(request, "Snippet saved to your library.")
        return redirect("snippets:detail", pk=snippet.pk)
    return render(request, "snippets/snippet_form.html", {"form": form, "page_title": "New snippet", "submit_label": "Save snippet"})


@login_required
def snippet_edit(request, pk):
    snippet = get_object_or_404(CodeSnippet, pk=pk)
    if not (request.user.is_admin or snippet.owner_id == request.user.id):
        raise PermissionDenied("You can only edit your own snippets.")
    form = CodeSnippetForm(request.POST or None, instance=snippet)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_activity(request.user, "updated", f"{request.user.username} updated snippet “{snippet.title}”")
        messages.success(request, "Snippet updated.")
        return redirect("snippets:detail", pk=snippet.pk)
    return render(request, "snippets/snippet_form.html", {"form": form, "snippet": snippet, "page_title": "Edit snippet", "submit_label": "Save changes"})


@login_required
@require_POST
def snippet_delete(request, pk):
    snippet = get_object_or_404(CodeSnippet, pk=pk)
    if not (request.user.is_admin or snippet.owner_id == request.user.id):
        raise PermissionDenied("You can only delete your own snippets.")
    title = snippet.title
    snippet.delete()
    messages.success(request, f"Snippet “{title}” deleted.")
    return redirect("snippets:list")
