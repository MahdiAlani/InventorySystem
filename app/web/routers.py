from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response, RedirectResponse
from fastapi import Cookie
from fastapi.templating import Jinja2Templates
from pathlib import Path
from app.services.auth import login, logout as logout_service
from app.db.sqlite import get_db
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.core.security import verify_token, create_access_token

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")

router = APIRouter()

# home
@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@router.get("/login", response_class=HTMLResponse)
def login_get(request: Request, access: str = Cookie(None, alias="access_token"), refresh: str = Cookie(None, alias="refresh_token")):
    if access:
        try:
            verify_token(access, "access")
            return RedirectResponse("/")
        except HTTPException:
            pass

    if refresh:
        try:
            user_id = verify_token(refresh, "refresh")
            resp = RedirectResponse("/")
            resp.set_cookie("access_token", create_access_token(user_id), httponly=True)
            return resp
        except HTTPException:
            pass

    return templates.TemplateResponse("login.html", {"request": request})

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

    try:
        login(
            response=resp,
            form_data=form_data,
            db=db,
        )
    except HTTPException:
        return HTMLResponse(
            "<p class='text-red-600 text-sm'>Invalid credentials</p>",
            status_code=401,
        )

    resp.headers["HX-Redirect"] = "/"
    return resp

@router.post("/logout")
def logout(resp: Response):
    """Clear access and refresh tokens."""
    response = RedirectResponse("/login", status_code=303)
    logout_service(response)  # Clear cookies on the redirect response
    return response
    