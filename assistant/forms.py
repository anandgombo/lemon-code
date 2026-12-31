from django import forms

from core.forms import StyledFormMixin
from core.permissions import visible_projects
from projects.models import Project
from snippets.models import CodeSnippet

ACTIONS = [
    ("explain", "Explain code"),
    ("task_description", "Generate task description"),
    ("debug", "Suggest debugging steps"),
    ("summarize_project", "Summarize project activity"),
]

LANGUAGES = [("", "Auto / other")] + list(CodeSnippet.Language.choices)


class AssistantForm(StyledFormMixin, forms.Form):
    action = forms.ChoiceField(choices=ACTIONS, widget=forms.RadioSelect)
    language = forms.ChoiceField(choices=LANGUAGES, required=False)
    project = forms.ModelChoiceField(queryset=Project.objects.none(), required=False, empty_label="Choose a project")
    topic = forms.CharField(
        required=False,
        max_length=500,
        label="Title or question",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Explain the auth backend, or: Add CSV export to reports"}),
    )
    code = forms.CharField(
        required=False,
        label="Code or error output",
        widget=forms.Textarea(attrs={"rows": 10, "spellcheck": "false", "class": "form-control code-editor", "placeholder": "Paste code or a traceback here..."}),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = visible_projects(user).order_by("title")

    def clean(self):
        cleaned = super().clean()
        action = cleaned.get("action")
        if action == "summarize_project" and not cleaned.get("project"):
            self.add_error("project", "Select a project to summarize.")
        if action == "explain" and not (cleaned.get("code") or "").strip():
            self.add_error("code", "Paste some code for the assistant to explain.")
        if action == "task_description" and not (cleaned.get("topic") or "").strip():
            self.add_error("topic", "Enter a task title.")
        if action == "debug" and not ((cleaned.get("topic") or "").strip() or (cleaned.get("code") or "").strip()):
            self.add_error("topic", "Describe the problem or paste the error output.")
        return cleaned
