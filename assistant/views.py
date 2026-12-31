from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from . import services
from .forms import AssistantForm


@login_required
def assistant_index(request):
    form = AssistantForm(request.POST or None, user=request.user)
    result = None
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        result = services.run_assistant(
            data["action"],
            code=data.get("code", ""),
            topic=data.get("topic", ""),
            language=data.get("language", ""),
            project=data.get("project"),
        )
    return render(request, "assistant/index.html", {"form": form, "result": result, "ai_configured": services.is_configured()})
