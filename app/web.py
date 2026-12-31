from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

import jwt
from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.templating import Jinja2Templates
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError

from app.auth import get_current_user
from app.config import JWT_SECRET
from app.routers.auth import login, signup
from app.routers.claims import (
    create_claim,
    list_budgets,
    list_claims,
    update_claim,
    withdraw_claim,
)
from app.schemas import ClaimCreate, ClaimStatusUpdate, LoginIn, SignupIn
from app.services import (
    get_budget_summary,
    get_claim_audit_history,
    transition_claim_status,
)


router = APIRouter()

template_directory = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(template_directory))


def get_cookie_user(request: Request):
    token = request.cookies.get("access_token")

    if not token:
        return None

    try:
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials=token,
        )
        return get_current_user(credentials)
    except (HTTPException, InvalidTokenError):
        return None


def get_error_detail(exception: HTTPException) -> str:
    if isinstance(exception.detail, str):
        return exception.detail
    return "Request failed."


def claims_redirect(user: dict, period: str | None = None) -> str:
    if user["role"] in ("exec", "treasurer"):
        redirect_url = "/ui/claims/all"
        if period is not None:
            return f"{redirect_url}?{urlencode({'period': period})}"
        return redirect_url
    return "/ui/claims"


@router.api_route("/", methods=["GET", "HEAD"])
def home(request: Request):
    user = get_cookie_user(request)

    if user is None:
        return RedirectResponse("/ui/login", status_code=303)

    return RedirectResponse(claims_redirect(user), status_code=303)


def render_claims(
    request: Request,
    user: dict,
    all_claims: bool,
    error: str | None = None,
    msg: str | None = None,
    status_code: int = 200,
    period: str = "2026-27",
    form_values: dict[str, str] | None = None,
    editing_claim_id: int | None = None,
):
    claims = list_claims(user=user)
    audit_history = {
        claim["id"]: get_claim_audit_history(claim["id"], user)
        for claim in claims
    }
    budgets = list_budgets()
    budget_summary = []
    periods = []

    if all_claims:
        budget_summary = get_budget_summary(period)
        periods = sorted(
            {budget["period"] for budget in budgets} | {"2026-27", period},
            reverse=True,
        )

    return templates.TemplateResponse(
        request,
        "claims.html",
        {
            "claims": claims,
            "budgets": budgets,
            "budget_summary": budget_summary,
            "periods": periods,
            "selected_period": period,
            "role": user["role"],
            "user_id": user["id"],
            "title": "All claims" if all_claims else "My claims",
            "error": error,
            "msg": msg,
            "audit_history": audit_history,
            "form_values": form_values or {},
            "editing_claim_id": editing_claim_id,
        },
        status_code=status_code,
    )


@router.get("/ui/signup")
def signup_page(request: Request):
    return templates.TemplateResponse(
        request,
        "signup.html",
        {"name": "", "email": "", "error": None},
    )


@router.post("/ui/signup")
def signup_submit(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
):
    name = name.strip()
    email = email.strip()

    if not name or not email or not password:
        return templates.TemplateResponse(
            request,
            "signup.html",
            {
                "name": name,
                "email": email,
                "error": "Name, email and password are required.",
            },
            status_code=422,
        )

    try:
        signup(SignupIn(name=name, email=email, password=password))
    except HTTPException as exception:
        return templates.TemplateResponse(
            request,
            "signup.html",
            {
                "name": name,
                "email": email,
                "error": get_error_detail(exception),
            },
            status_code=exception.status_code,
        )

    return RedirectResponse(
        "/ui/login?msg=Account+created.+Please+log+in.",
        status_code=303,
    )


@router.get("/ui/login")
def login_page(request: Request, msg: str | None = None):
    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "email": "",
            "error": None,
            "msg": msg,
        },
    )


@router.post("/ui/login")
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
):
    email = email.strip()

    if not email or not password:
        return templates.TemplateResponse(
            request,
            "login.html",
            {
                "email": email,
                "error": "Email and password are required.",
                "msg": None,
            },
            status_code=422,
        )

    try:
        result = login(LoginIn(email=email, password=password))
    except HTTPException:
        return templates.TemplateResponse(
            request,
            "login.html",
            {
                "email": email,
                "error": "Incorrect email or password.",
                "msg": None,
            },
            status_code=401,
        )

    access_token = result["access_token"]

    try:
        payload = jwt.decode(
            access_token,
            JWT_SECRET,
            algorithms=["HS256"],
        )
        role = payload["role"]
    except (InvalidTokenError, KeyError):
        return templates.TemplateResponse(
            request,
            "login.html",
            {
                "email": email,
                "error": "Could not determine your account role.",
                "msg": None,
            },
            status_code=401,
        )

    redirect_url = (
        "/ui/claims/all"
        if role in ("exec", "treasurer")
        else "/ui/claims"
    )

    response = RedirectResponse(redirect_url, status_code=303)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/",
        max_age=8 * 60 * 60,
    )
    return response


@router.get("/ui/claims")
def member_claims(request: Request):
    user = get_cookie_user(request)

    if user is None:
        return RedirectResponse("/ui/login", status_code=303)

    return render_claims(request, user, all_claims=False)


@router.get("/ui/claims/all")
def all_claims(request: Request, period: str = "2026-27"):
    user = get_cookie_user(request)

    if user is None:
        return RedirectResponse("/ui/login", status_code=303)

    if user["role"] not in ("exec", "treasurer"):
        raise HTTPException(status_code=403, detail="Forbidden")

    return render_claims(
        request,
        user,
        all_claims=True,
        period=period,
    )


@router.post("/ui/claims")
def submit_claim(
    request: Request,
    budget_id: int = Form(...),
    amount: str = Form(...),
    description: str = Form(...),
    receipt_url: str = Form(...),
    period: str = Form("2026-27"),
):
    user = get_cookie_user(request)

    if user is None:
        return RedirectResponse("/ui/login", status_code=303)

    form_values = {
        "budget_id": str(budget_id),
        "amount": amount,
        "description": description,
        "receipt_url": receipt_url,
    }

    try:
        body = ClaimCreate(
            budget_id=budget_id,
            amount=Decimal(amount),
            description=description.strip(),
            receipt_url=receipt_url.strip(),
        )
        create_claim(body=body, user=user)
    except (ValidationError, ValueError):
        all_claims_view = user["role"] in ("exec", "treasurer")
        return render_claims(
            request,
            user,
            all_claims=all_claims_view,
            error="Invalid claim. Check the amount and required fields.",
            status_code=422,
            period=period,
            form_values=form_values,
        )
    except HTTPException as exception:
        all_claims_view = user["role"] in ("exec", "treasurer")
        return render_claims(
            request,
            user,
            all_claims=all_claims_view,
            error=get_error_detail(exception),
            status_code=exception.status_code,
            period=period,
            form_values=form_values,
        )

    return RedirectResponse(
        claims_redirect(user, period),
        status_code=303,
    )


@router.post("/ui/claims/{claim_id}/update")
def submit_claim_update(
    request: Request,
    claim_id: int,
    budget_id: int = Form(...),
    amount: str = Form(...),
    description: str = Form(...),
    receipt_url: str = Form(...),
    period: str = Form("2026-27"),
):
    user = get_cookie_user(request)

    if user is None:
        return RedirectResponse("/ui/login", status_code=303)

    form_values = {
        "budget_id": str(budget_id),
        "amount": amount,
        "description": description,
        "receipt_url": receipt_url,
    }

    try:
        body = ClaimCreate(
            budget_id=budget_id,
            amount=Decimal(amount),
            description=description.strip(),
            receipt_url=receipt_url.strip(),
        )
        update_claim(claim_id=claim_id, body=body, user=user)
    except (ValidationError, ValueError):
        all_claims_view = user["role"] in ("exec", "treasurer")
        return render_claims(
            request,
            user,
            all_claims=all_claims_view,
            error="Invalid claim update.",
            status_code=422,
            period=period,
            form_values=form_values,
            editing_claim_id=claim_id,
        )
    except HTTPException as exception:
        all_claims_view = user["role"] in ("exec", "treasurer")
        return render_claims(
            request,
            user,
            all_claims=all_claims_view,
            error=get_error_detail(exception),
            status_code=exception.status_code,
            period=period,
            form_values=form_values,
            editing_claim_id=claim_id,
        )

    return RedirectResponse(
        claims_redirect(user, period),
        status_code=303,
    )


@router.post("/ui/claims/{claim_id}/withdraw")
def submit_claim_withdraw(
    request: Request,
    claim_id: int,
    period: str = Form("2026-27"),
):
    user = get_cookie_user(request)

    if user is None:
        return RedirectResponse("/ui/login", status_code=303)

    try:
        withdraw_claim(claim_id=claim_id, user=user)
    except HTTPException as exception:
        all_claims_view = user["role"] in ("exec", "treasurer")
        return render_claims(
            request,
            user,
            all_claims=all_claims_view,
            error=get_error_detail(exception),
            status_code=exception.status_code,
            period=period,
        )

    return RedirectResponse(
        claims_redirect(user, period),
        status_code=303,
    )


@router.post("/ui/claims/{claim_id}/status")
def submit_claim_outcome(
    request: Request,
    claim_id: int,
    new_status: str = Form(...),
    period: str = Form("2026-27"),
):
    user = get_cookie_user(request)

    if user is None:
        return RedirectResponse("/ui/login", status_code=303)

    try:
        body = ClaimStatusUpdate(status=new_status)
        transition_claim_status(claim_id, body.status, user)
    except ValidationError:
        all_claims_view = user["role"] in ("exec", "treasurer")
        return render_claims(
            request,
            user,
            all_claims=all_claims_view,
            error="Invalid claim status.",
            status_code=422,
            period=period,
        )
    except HTTPException as exception:
        all_claims_view = user["role"] in ("exec", "treasurer")
        return render_claims(
            request,
            user,
            all_claims=all_claims_view,
            error=get_error_detail(exception),
            status_code=exception.status_code,
            period=period,
        )

    return RedirectResponse(
        claims_redirect(user, period),
        status_code=303,
    )


@router.post("/ui/logout")
def logout(request: Request):
    response = RedirectResponse("/ui/login", status_code=303)
    response.delete_cookie("access_token", path="/")
    return response