from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
import os
from typing import Any, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

try:
    from .auth import (
        create_access_token,
        decode_access_token,
        hash_password,
        normalize_email,
        verify_password,
    )
    from .database import (
        close_db,
        connect_db,
        get_deletion_logs_collection,
        get_students_collection,
        get_users_collection,
        ping_db,
        serialize_deletion_log,
        serialize_student,
        serialize_user,
    )
    from .github_service import fetch_public_repos
    from .models import (
        AuthResponse,
        CategoryStat,
        CohortStats,
        DeletePortfolioRequest,
        DeletionLogOut,
        GitHubRepoProject,
        LoginRequest,
        RegisterRequest,
        ReviewCreate,
        StudentCreate,
        StudentOut,
        StudentUpdate,
        TopSkillStat,
        UserOut,
    )
except ImportError:
    from auth import (
        create_access_token,
        decode_access_token,
        hash_password,
        normalize_email,
        verify_password,
    )
    from database import (
        close_db,
        connect_db,
        get_deletion_logs_collection,
        get_students_collection,
        get_users_collection,
        ping_db,
        serialize_deletion_log,
        serialize_student,
        serialize_user,
    )
    from github_service import fetch_public_repos
    from models import (
        AuthResponse,
        CategoryStat,
        CohortStats,
        DeletePortfolioRequest,
        DeletionLogOut,
        GitHubRepoProject,
        LoginRequest,
        RegisterRequest,
        ReviewCreate,
        StudentCreate,
        StudentOut,
        StudentUpdate,
        TopSkillStat,
        UserOut,
    )

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Connect to MongoDB Atlas on startup and close cleanly on shutdown."""
    try:
        await connect_db()
    except Exception as exc:  # pragma: no cover - surfaced via /api/health
        logger.error("Failed to connect to MongoDB on startup: %s", exc)
    yield
    await close_db()


app = FastAPI(
    title="SkillFolio API",
    version="1.0.0",
    description="REST API for SkillFolio — Students Skill Portfolio powered by FastAPI and MongoDB Atlas.",
    lifespan=lifespan,
)

_raw_origins = os.getenv("CORS_ORIGINS", "*").strip()
_allowed_origins = (
    ["*"]
    if _raw_origins == "*"
    else [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=_allowed_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_collection() -> Any:
    """FastAPI dependency returning the active students collection."""
    try:
        return get_students_collection()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


def get_users_col() -> Any:
    """FastAPI dependency returning the active users collection."""
    try:
        return get_users_collection()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


def get_deletion_logs_col() -> Any:
    """FastAPI dependency returning the active deletion logs collection."""
    try:
        return get_deletion_logs_collection()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


def get_github_fetcher() -> Any:
    """FastAPI dependency returning the public GitHub repo fetcher."""
    return fetch_public_repos


async def check_db_health() -> bool:
    """FastAPI dependency checking MongoDB Atlas health."""
    return await ping_db()


security = HTTPBearer(auto_error=False)


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    users_col: Any = Depends(get_users_col),
) -> Optional[dict[str, Any]]:
    """Return the authenticated user if a valid Bearer token is present, else None."""
    if not credentials or not credentials.credentials:
        return None
    try:
        payload = decode_access_token(credentials.credentials)
        oid = ObjectId(payload["sub"])
    except (ValueError, InvalidId, TypeError):
        return None
    user_doc = await users_col.find_one({"_id": oid})
    if not user_doc:
        return None
    return serialize_user(user_doc)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    users_col: Any = Depends(get_users_col),
) -> dict[str, Any]:
    """Require a valid authenticated user or raise 401."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    try:
        payload = decode_access_token(credentials.credentials)
        oid = ObjectId(payload["sub"])
    except (ValueError, InvalidId, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session.",
        ) from exc

    user_doc = await users_col.find_one({"_id": oid})
    if not user_doc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account no longer exists.",
        )
    return serialize_user(user_doc)


async def require_student(
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Require an authenticated student account."""
    if user["role"] != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student account required.",
        )
    return user


async def require_admin(
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Require an authenticated admin account."""
    if user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin account required.",
        )
    return user


async def _build_user_out(
    user_dict: dict[str, Any],
    students_col: Any,
    deletion_logs_col: Any,
) -> UserOut:
    """Enrich a serialized user with active portfolio ID and any deletion notice."""
    portfolio_id: Optional[str] = None
    deletion_notice: Optional[DeletionLogOut] = None

    if user_dict["role"] == "student":
        portfolio = await students_col.find_one({"owner_user_id": user_dict["id"]})
        if portfolio:
            portfolio_id = str(portfolio["_id"])
        else:
            logs = await deletion_logs_col.find(
                {"owner_user_id": user_dict["id"]}
            ).to_list(length=50)
            if logs:
                logs.sort(key=lambda item: item.get("deleted_at", ""), reverse=True)
                deletion_notice = DeletionLogOut(**serialize_deletion_log(logs[0]))

    return UserOut(
        **user_dict,
        portfolio_id=portfolio_id,
        deletion_notice=deletion_notice,
    )


def _parse_object_id(student_id: str) -> ObjectId:
    try:
        return ObjectId(student_id)
    except (InvalidId, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid student ID format.",
        ) from exc


def _matches_filters(
    doc: dict[str, Any],
    q: Optional[str],
    skill: Optional[str],
    category: Optional[str],
    min_proficiency: Optional[int],
    year: Optional[str],
) -> bool:
    if year and doc.get("year", "").lower() != year.strip().lower():
        return False

    if q:
        needle = q.strip().lower()
        visible_repo_names = (
            [r.get("name", "") for r in doc.get("github_repos", []) if r.get("visible", True)]
            if doc.get("show_github_repos")
            else []
        )
        haystack_parts = [
            doc.get("name", ""),
            doc.get("major", ""),
            doc.get("bio", ""),
            doc.get("email", ""),
            *(s.get("name", "") for s in doc.get("skills", [])),
            *(p.get("title", "") for p in doc.get("projects", [])),
            *visible_repo_names,
        ]
        if not any(needle in part.lower() for part in haystack_parts):
            return False

    if skill or category or min_proficiency is not None:
        skills = doc.get("skills", [])
        skill_needle = skill.strip().lower() if skill else None
        cat_needle = category.strip().lower() if category else None

        def _skill_ok(item: dict[str, Any]) -> bool:
            if skill_needle and skill_needle not in item.get("name", "").lower():
                return False
            if cat_needle and item.get("category", "").lower() != cat_needle:
                return False
            if min_proficiency is not None and item.get("proficiency", 0) < min_proficiency:
                return False
            return True

        if not any(_skill_ok(item) for item in skills):
            return False

    return True


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint with API navigation links."""
    return {
        "service": "SkillFolio API",
        "health": "/api/health",
        "docs": "/docs",
    }


@app.get("/api/health")
async def health_check(is_healthy: bool = Depends(check_db_health)) -> dict[str, str]:
    """Verify API and MongoDB Atlas connectivity."""
    if not is_healthy:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not connected.",
        )
    return {"status": "ok", "database": "connected"}


@app.post("/api/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register_student(
    payload: RegisterRequest,
    users_col: Any = Depends(get_users_col),
) -> AuthResponse:
    """Register a new student account and return a JWT access token."""
    name = payload.name.strip()
    email = normalize_email(payload.email)
    if not name or "@" not in email or "." not in email.split("@", 1)[-1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid name and email address.",
        )

    existing = await users_col.find_one({"email": email})
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user_doc = {
        "name": name,
        "email": email,
        "password_hash": hash_password(payload.password),
        "role": "student",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    result = await users_col.insert_one(user_doc)
    created = await users_col.find_one({"_id": result.inserted_id})
    user_dict = serialize_user(created)
    token = create_access_token(user_dict)
    return AuthResponse(access_token=token, user=UserOut(**user_dict))


@app.post("/api/auth/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    users_col: Any = Depends(get_users_col),
    students_col: Any = Depends(get_collection),
    deletion_logs_col: Any = Depends(get_deletion_logs_col),
) -> AuthResponse:
    """Authenticate a student or admin user and return a JWT access token."""
    email = normalize_email(payload.email)
    user_doc = await users_col.find_one({"email": email})
    if not user_doc or not verify_password(payload.password, user_doc.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user_dict = serialize_user(user_doc)
    token = create_access_token(user_dict)
    user_out = await _build_user_out(user_dict, students_col, deletion_logs_col)
    return AuthResponse(access_token=token, user=user_out)


@app.get("/api/auth/me", response_model=UserOut)
async def auth_me(
    current_user: dict[str, Any] = Depends(get_current_user),
    students_col: Any = Depends(get_collection),
    deletion_logs_col: Any = Depends(get_deletion_logs_col),
) -> UserOut:
    """Return the currently authenticated user profile and portfolio link."""
    return await _build_user_out(current_user, students_col, deletion_logs_col)


@app.get("/api/me/portfolio", response_model=StudentOut)
async def get_my_portfolio(
    current_user: dict[str, Any] = Depends(require_student),
    collection: Any = Depends(get_collection),
) -> StudentOut:
    """Return the authenticated student's own portfolio including hidden GitHub repos."""
    doc = await collection.find_one({"owner_user_id": current_user["id"]})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="You have not created a portfolio yet.",
        )
    return StudentOut(**serialize_student(doc, include_hidden_repos=True))


@app.get("/api/github/repos", response_model=list[GitHubRepoProject])
async def list_github_public_repos(
    github_url: str = Query(..., min_length=1, description="GitHub profile URL or username"),
    _: dict[str, Any] = Depends(require_student),
    github_fetcher: Any = Depends(get_github_fetcher),
) -> list[GitHubRepoProject]:
    """Fetch public GitHub repositories for a student's GitHub profile."""
    try:
        repos = await github_fetcher(github_url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return [GitHubRepoProject(**repo) for repo in repos]


@app.get("/api/students", response_model=list[StudentOut])
async def list_students(
    q: Optional[str] = Query(default=None, description="Search name, major, bio, or skills"),
    skill: Optional[str] = Query(default=None, description="Filter by skill name"),
    category: Optional[str] = Query(default=None, description="Filter by skill category"),
    min_proficiency: Optional[int] = Query(default=None, ge=1, le=5),
    year: Optional[str] = Query(default=None, description="Filter by academic year"),
    current_user: Optional[dict[str, Any]] = Depends(get_optional_user),
    collection: Any = Depends(get_collection),
) -> list[StudentOut]:
    """List student portfolios with optional search and skill filters."""
    docs = await collection.find({}).to_list(length=1000)
    filtered = [
        serialize_student(
            doc,
            include_hidden_repos=(
                current_user is not None and doc.get("owner_user_id") == current_user["id"]
            ),
        )
        for doc in docs
        if _matches_filters(doc, q, skill, category, min_proficiency, year)
    ]
    filtered.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return [StudentOut(**item) for item in filtered]


@app.get("/api/students/{student_id}", response_model=StudentOut)
async def get_student(
    student_id: str,
    current_user: Optional[dict[str, Any]] = Depends(get_optional_user),
    collection: Any = Depends(get_collection),
) -> StudentOut:
    """Fetch a single student portfolio by ID."""
    oid = _parse_object_id(student_id)
    doc = await collection.find_one({"_id": oid})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )
    is_owner = current_user is not None and doc.get("owner_user_id") == current_user["id"]
    return StudentOut(**serialize_student(doc, include_hidden_repos=is_owner))


@app.post("/api/students", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
async def create_student(
    payload: StudentCreate,
    current_user: dict[str, Any] = Depends(require_student),
    collection: Any = Depends(get_collection),
) -> StudentOut:
    """Create a portfolio for the authenticated student (one per student)."""
    existing = await collection.find_one({"owner_user_id": current_user["id"]})
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a portfolio. Edit your existing portfolio instead.",
        )

    doc = payload.model_dump()
    doc["owner_user_id"] = current_user["id"]
    doc["reviews"] = []
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    result = await collection.insert_one(doc)
    created = await collection.find_one({"_id": result.inserted_id})
    return StudentOut(**serialize_student(created, include_hidden_repos=True))


@app.put("/api/students/{student_id}", response_model=StudentOut)
async def update_student(
    student_id: str,
    payload: StudentUpdate,
    current_user: dict[str, Any] = Depends(require_student),
    collection: Any = Depends(get_collection),
) -> StudentOut:
    """Update the authenticated student's own portfolio."""
    oid = _parse_object_id(student_id)
    existing = await collection.find_one({"_id": oid})
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )
    if existing.get("owner_user_id") != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your own portfolio.",
        )

    updated_doc = payload.model_dump()
    updated_doc["owner_user_id"] = existing.get("owner_user_id")
    updated_doc["reviews"] = existing.get("reviews", [])
    updated_doc["created_at"] = existing.get(
        "created_at", datetime.now(timezone.utc).isoformat()
    )
    await collection.replace_one({"_id": oid}, updated_doc)
    saved = await collection.find_one({"_id": oid})
    return StudentOut(**serialize_student(saved, include_hidden_repos=True))


@app.delete("/api/students/{student_id}")
async def delete_student(
    student_id: str,
    payload: DeletePortfolioRequest,
    current_user: dict[str, Any] = Depends(require_admin),
    collection: Any = Depends(get_collection),
    deletion_logs_col: Any = Depends(get_deletion_logs_col),
) -> dict[str, Any]:
    """Delete a student portfolio (Admin only) with a required review/reason."""
    reason = payload.reason.strip()
    if len(reason) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Deletion review reason must be at least 5 characters.",
        )

    oid = _parse_object_id(student_id)
    existing = await collection.find_one({"_id": oid})
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    log_doc = {
        "student_id": student_id,
        "owner_user_id": existing.get("owner_user_id"),
        "student_name": existing.get("name", "Unknown"),
        "student_email": existing.get("email", ""),
        "deleted_by_id": current_user["id"],
        "deleted_by_name": current_user["name"],
        "reason": reason,
        "prior_reviews_count": len(existing.get("reviews", [])),
        "deleted_at": datetime.now(timezone.utc).isoformat(),
    }
    log_res = await deletion_logs_col.insert_one(log_doc)
    saved_log = await deletion_logs_col.find_one({"_id": log_res.inserted_id})

    await collection.delete_one({"_id": oid})
    return {
        "deleted": True,
        "id": student_id,
        "log": DeletionLogOut(**serialize_deletion_log(saved_log)),
    }


@app.post(
    "/api/students/{student_id}/reviews",
    response_model=StudentOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_portfolio_review(
    student_id: str,
    payload: ReviewCreate,
    current_user: dict[str, Any] = Depends(require_admin),
    collection: Any = Depends(get_collection),
) -> StudentOut:
    """Add an admin review to a student portfolio."""
    comment = payload.comment.strip()
    if len(comment) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Review comment must be at least 3 characters.",
        )

    oid = _parse_object_id(student_id)
    existing = await collection.find_one({"_id": oid})
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    review_item = {
        "id": str(ObjectId()),
        "reviewer_id": current_user["id"],
        "reviewer_name": current_user["name"],
        "rating": payload.rating,
        "comment": comment,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    reviews = list(existing.get("reviews", []))
    reviews.append(review_item)
    existing["reviews"] = reviews
    await collection.replace_one({"_id": oid}, existing)
    saved = await collection.find_one({"_id": oid})
    return StudentOut(**serialize_student(saved))


@app.delete("/api/students/{student_id}/reviews/{review_id}", response_model=StudentOut)
async def delete_portfolio_review(
    student_id: str,
    review_id: str,
    _: dict[str, Any] = Depends(require_admin),
    collection: Any = Depends(get_collection),
) -> StudentOut:
    """Remove an admin review from a student portfolio."""
    oid = _parse_object_id(student_id)
    existing = await collection.find_one({"_id": oid})
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    reviews = existing.get("reviews", [])
    remaining = [r for r in reviews if r.get("id") != review_id]
    if len(remaining) == len(reviews):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found.",
        )

    existing["reviews"] = remaining
    await collection.replace_one({"_id": oid}, existing)
    saved = await collection.find_one({"_id": oid})
    return StudentOut(**serialize_student(saved))


@app.get("/api/admin/deletion-logs", response_model=list[DeletionLogOut])
async def list_deletion_logs(
    _: dict[str, Any] = Depends(require_admin),
    deletion_logs_col: Any = Depends(get_deletion_logs_col),
) -> list[DeletionLogOut]:
    """Return portfolio deletion audit logs newest-first (Admin only)."""
    docs = await deletion_logs_col.find({}).to_list(length=500)
    docs.sort(key=lambda item: item.get("deleted_at", ""), reverse=True)
    return [DeletionLogOut(**serialize_deletion_log(doc)) for doc in docs]


@app.get("/api/stats", response_model=CohortStats)
async def get_stats(collection: Any = Depends(get_collection)) -> CohortStats:
    """Compute cohort-wide skill distribution and proficiency statistics."""
    docs = await collection.find({}).to_list(length=1000)

    total_students = len(docs)
    total_skills = 0
    proficiency_sum = 0

    category_buckets: dict[str, list[int]] = {}
    skill_buckets: dict[str, list[int]] = {}

    for doc in docs:
        for skill in doc.get("skills", []):
            prof = int(skill.get("proficiency", 0))
            cat = skill.get("category", "Other")
            name = skill.get("name", "").strip()

            total_skills += 1
            proficiency_sum += prof
            category_buckets.setdefault(cat, []).append(prof)
            if name:
                skill_buckets.setdefault(name, []).append(prof)

    avg_proficiency = round(proficiency_sum / total_skills, 2) if total_skills else 0.0

    categories = [
        CategoryStat(
            category=cat,
            count=len(vals),
            avg_proficiency=round(sum(vals) / len(vals), 2),
        )
        for cat, vals in category_buckets.items()
    ]
    categories.sort(key=lambda item: (-item.count, -item.avg_proficiency, item.category))

    top_category = categories[0].category if categories else None

    top_skills = [
        TopSkillStat(
            name=name,
            count=len(vals),
            avg_proficiency=round(sum(vals) / len(vals), 2),
        )
        for name, vals in skill_buckets.items()
    ]
    top_skills.sort(key=lambda item: (-item.count, -item.avg_proficiency, item.name))

    return CohortStats(
        total_students=total_students,
        total_skills=total_skills,
        avg_proficiency=avg_proficiency,
        top_category=top_category,
        categories=categories,
        top_skills=top_skills[:8],
    )

