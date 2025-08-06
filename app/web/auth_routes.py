"""Authentication related web routes."""
from fastapi import APIRouter, Request, Form, Depends, Cookie
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db.sqlite import get_db
from app.core.security import verify_token, create_access_token, REFRESH_TOKEN_KEY
from app.models.user import User
from app.services.auth import login, logout as logout_service
from app.web.utils import templates


router = APIRouter()


@router.get("/login", response_class=HTMLResponse)
def login_get(
    request: Request, 
    access: str = Cookie(None, alias="access_token"), 
    refresh: str = Cookie(None, alias="refresh_token"), 
    db: Session = Depends(get_db)
):
    if access:
        try:
            user_id = verify_token(access, "access")
            # Verify user still exists in database
            user = db.get(User, user_id)
            if user:
                return RedirectResponse("/")
        except Exception:
            pass

    if refresh:
        try:
            user_id = verify_token(refresh, "refresh")
            # Verify user still exists in database
            user = db.get(User, user_id)
            if user:
                resp = RedirectResponse("/")
                resp.set_cookie("access_token", create_access_token(user_id), httponly=True, path="/")
                return resp
        except Exception:
            pass

    # Clear any invalid cookies before showing login page
    response = templates.TemplateResponse("login.html", {"request": request, "is_authenticated": False})
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    
    # If we reached here, any existing tokens are invalid, so clear them
    if access or refresh:
        response.delete_cookie(key="access_token", path="/")
        response.delete_cookie(key=REFRESH_TOKEN_KEY, path="/")
    
    return response


@router.post("/login")
async def login_submit(
    request: Request,
    db: Session = Depends(get_db),
    username: str = Form(...),
    password: str = Form(...)
):
    form_data = OAuth2PasswordRequestForm(
        username=username,
        password=password,
        scope="",
        grant_type="password",
        client_id=None,
        client_secret=None
    )
    
    resp = HTMLResponse(status_code=200)
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"

    try:
        login(
            response=resp,
            form_data=form_data,
            db=db,
        )
    except Exception:
        error_resp = HTMLResponse(
            """
            <div class="flex items-center gap-2 p-4 text-sm text-red-800 rounded-lg bg-red-50" role="alert">
                <svg class="flex-shrink-0 w-4 h-4" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" fill="currentColor" viewBox="0 0 20 20">
                    <path d="M10 .5a9.5 9.5 0 1 0 9.5 9.5A9.51 9.51 0 0 0 10 .5ZM9.5 4a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3ZM12 15H8a1 1 0 0 1 0-2h1v-3H8a1 1 0 0 1 0-2h2a1 1 0 0 1 1 1v4h1a1 1 0 0 1 0 2Z"/>
                </svg>
                <span>Invalid email or password</span>
            </div>
            """,
            status_code=401,
        )
        error_resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        error_resp.headers["Pragma"] = "no-cache"
        error_resp.headers["Expires"] = "0"
        return error_resp

    resp.headers["HX-Redirect"] = "/"
    return resp


@router.post("/logout")
def logout():
    """Clear access and refresh tokens."""
    response = RedirectResponse("/login", status_code=303)
    logout_service(response)  # Clear cookies on the redirect response
    return response


@router.get("/logout")
def logout_get():
    """Handle browser navigation to /logout."""
    response = RedirectResponse("/login", status_code=303)
    logout_service(response)  # Clear cookies on the redirect response
    return response