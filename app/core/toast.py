import json
from typing import Optional
from fastapi.responses import Response

__all__ = ["toast_response", "create_toast"]

def toast_response(message: str, *, success: bool = True, redirect: Optional[str] = None, status_code: int = 200) -> Response:
    """Return a FastAPI Response that instructs HTMX to show a toast.

    Parameters
    ----------
    message:
        Text to display in the toast.
    success:
        Whether to style it as success (True) or error (False).
    redirect:
        Optional URL to redirect to after the toast has been shown for ~3s.
    status_code:
        HTTP status code for the response. Use 2xx for success, 4xx/5xx for error.
    """
    payload = {"toast": {"message": message, "success": success}}
    if redirect:
        payload["toast"]["redirect"] = redirect
    return Response(content="", status_code=status_code, headers={"HX-Trigger": json.dumps(payload)})

def toast_redirect(message: str, redirect: str, *, success: bool = True, status_code: int = 200) -> Response:
    """Shortcut for a toast that always redirects the whole page after showing.

    This is useful after successful saves so the page reflects the latest data.
    """
    return toast_response(message, success=success, redirect=redirect, status_code=status_code)


def create_toast(message: str, toast_type: str = "success", *, redirect: Optional[str] = None, status_code: int = 200) -> Response:
    """Convenience wrapper around ``toast_response`` for backwards compatibility.

    Parameters
    ----------
    message:
        Text to display in the toast.
    toast_type:
        "success" for positive messages, anything else (e.g. "error") for negative.
    redirect:
        Optional URL to redirect to after the toast has been shown for ~3s.
    status_code:
        HTTP status code for the response.
    """
    success = toast_type.lower() == "success"
    return toast_response(message, success=success, redirect=redirect, status_code=status_code)
 