from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
import os
from typing import Any, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware

try:
    from .database import (
        close_db,
        connect_db,
        get_students_collection,
        ping_db,
        serialize_student,
    )
    from .models import (
        CategoryStat,
        CohortStats,
        StudentCreate,
        StudentOut,
        StudentUpdate,
        TopSkillStat,
    )
except ImportError:
    from database import (
        close_db,
        connect_db,
        get_students_collection,
        ping_db,
        serialize_student,
    )
    from models import (
        CategoryStat,
        CohortStats,
        StudentCreate,
        StudentOut,
        StudentUpdate,
        TopSkillStat,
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
    title="Students Skill Portfolio API",
    version="1.0.0",
    description="REST API for the Students Skill Portfolio powered by FastAPI and MongoDB Atlas.",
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


async def check_db_health() -> bool:
    """FastAPI dependency checking MongoDB Atlas health."""
    return await ping_db()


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
        haystack_parts = [
            doc.get("name", ""),
            doc.get("major", ""),
            doc.get("bio", ""),
            doc.get("email", ""),
            *(s.get("name", "") for s in doc.get("skills", [])),
            *(p.get("title", "") for p in doc.get("projects", [])),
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
        "service": "Students Skill Portfolio API",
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


@app.get("/api/students", response_model=list[StudentOut])
async def list_students(
    q: Optional[str] = Query(default=None, description="Search name, major, bio, or skills"),
    skill: Optional[str] = Query(default=None, description="Filter by skill name"),
    category: Optional[str] = Query(default=None, description="Filter by skill category"),
    min_proficiency: Optional[int] = Query(default=None, ge=1, le=5),
    year: Optional[str] = Query(default=None, description="Filter by academic year"),
    collection: Any = Depends(get_collection),
) -> list[StudentOut]:
    """List student portfolios with optional search and skill filters."""
    docs = await collection.find({}).to_list(length=1000)
    filtered = [
        serialize_student(doc)
        for doc in docs
        if _matches_filters(doc, q, skill, category, min_proficiency, year)
    ]
    filtered.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return [StudentOut(**item) for item in filtered]


@app.get("/api/students/{student_id}", response_model=StudentOut)
async def get_student(
    student_id: str,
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
    return StudentOut(**serialize_student(doc))


@app.post("/api/students", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
async def create_student(
    payload: StudentCreate,
    collection: Any = Depends(get_collection),
) -> StudentOut:
    """Create a new student portfolio document."""
    doc = payload.model_dump()
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    result = await collection.insert_one(doc)
    created = await collection.find_one({"_id": result.inserted_id})
    return StudentOut(**serialize_student(created))


@app.put("/api/students/{student_id}", response_model=StudentOut)
async def update_student(
    student_id: str,
    payload: StudentUpdate,
    collection: Any = Depends(get_collection),
) -> StudentOut:
    """Update an existing student portfolio document."""
    oid = _parse_object_id(student_id)
    existing = await collection.find_one({"_id": oid})
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    updated_doc = payload.model_dump()
    updated_doc["created_at"] = existing.get(
        "created_at", datetime.now(timezone.utc).isoformat()
    )
    await collection.replace_one({"_id": oid}, updated_doc)
    saved = await collection.find_one({"_id": oid})
    return StudentOut(**serialize_student(saved))


@app.delete("/api/students/{student_id}")
async def delete_student(
    student_id: str,
    collection: Any = Depends(get_collection),
) -> dict[str, Any]:
    """Delete a student portfolio document."""
    oid = _parse_object_id(student_id)
    result = await collection.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )
    return {"deleted": True, "id": student_id}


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

