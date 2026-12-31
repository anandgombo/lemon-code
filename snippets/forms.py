from django import forms

from core.forms import StyledFormMixin

from .models import CodeSnippet


class CodeSnippetForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = CodeSnippet
        fields = ["title", "description", "language", "category", "tags", "code", "is_public"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "placeholder": "When should someone reach for this snippet?"}),
            "code": forms.Textarea(attrs={"rows": 16, "spellcheck": "false", "class": "form-control code-editor", "placeholder": "# Paste your code here\n"}),
            "tags": forms.TextInput(attrs={"placeholder": "django, orm, pagination"}),
            "title": forms.TextInput(attrs={"placeholder": "Paginated API endpoint"}),
        }
        help_texts = {"tags": "Comma-separated. Lowercase works best for filtering."}

    def clean_tags(self):
        raw = self.cleaned_data.get("tags", "")
        tags = []
        for tag in raw.split(","):
            cleaned = tag.strip().lower()
            if cleaned and cleaned not in tags:
                tags.append(cleaned)
        return ", ".join(tags[:12])

    def clean_code(self):
        code = self.cleaned_data["code"]
        if not code.strip():
            raise forms.ValidationError("Add some code to save this snippet.")
        return code


class SnippetFilterForm(forms.Form):
    q = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Search title, code, or tags..."}))
    language = forms.ChoiceField(required=False, choices=[("", "All languages")] + list(CodeSnippet.Language.choices), widget=forms.Select(attrs={"class": "form-select"}))
    category = forms.ChoiceField(required=False, choices=[("", "All categories")] + list(CodeSnippet.Category.choices), widget=forms.Select(attrs={"class": "form-select"}))
    scope = forms.ChoiceField(
        required=False,
        choices=[("", "Everything visible"), ("mine", "My snippets"), ("public", "Public only"), ("private", "My private")],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
