from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    """Add a stable machine-readable `code` to DRF error responses."""
    response = exception_handler(exc, context)
    if response is not None and isinstance(response.data, dict):
        code = getattr(exc, "default_code", "error")
        response.data.setdefault("code", code)
    return response
