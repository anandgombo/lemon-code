from django import forms


def style_form(form):
    """Apply Bootstrap-friendly classes to every widget without extra packages."""
    for name, field in form.fields.items():
        widget = field.widget
        existing = widget.attrs.get("class", "")
        if isinstance(widget, forms.CheckboxInput):
            css = "form-check-input"
        elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
            css = "form-select"
        elif isinstance(widget, forms.FileInput):
            css = "form-control"
        else:
            css = "form-control"
        widget.attrs["class"] = f"{existing} {css}".strip()
        if field.required:
            widget.attrs.setdefault("aria-required", "true")
    return form


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_form(self)
