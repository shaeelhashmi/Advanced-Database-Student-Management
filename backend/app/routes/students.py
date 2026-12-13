"""REST API routes for health check and Student CRUD operations."""

import math
import re
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import JSONResponse
from pymongo import ReturnDocument

from app.database import get_collection, ping_db
from app.schemas import StudentCreate, StudentOut, StudentUpdate

router = APIRouter(prefix="/api", tags=["students"])


def _validate_positive_id(student_id: int) -> int:
    if student_id <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="studentId must be a positive integer",
        )
    return student_id


@router.get("/health")
async def health_check():
    """Report API status and MongoDB (mongos) reachability."""
    is_connected = await ping_db()
    payload = {
        "status": "ok" if is_connected else "degraded",
        "api": "running",
        "mongodb": "connected" if is_connected else "disconnected",
    }
    code = status.HTTP_200_OK if is_connected else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=code, content=payload)


@router.get("/students")
async def list_students(
    search: Optional[str] = Query(default=None, description="Search by student name"),
    department: Optional[str] = Query(default=None, description="Filter by department"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
):
    """Return paginated students with optional name search and department filter."""
    col = get_collection()
    query_filter: dict = {}

    if search and search.strip():
        escaped = re.escape(search.strip())
        query_filter["name"] = {"$regex": escaped, "$options": "i"}

    if department and department.strip() and department.strip().lower() != "all":
        query_filter["department"] = department.strip()

    total = await col.count_documents(query_filter)
    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
    skip = (page - 1) * limit

    cursor = (
        col.find(query_filter, {"_id": 0})
        .sort("studentId", 1)
        .skip(skip)
        .limit(limit)
    )
    items = await cursor.to_list(length=limit)

    return {
        "data": items,
        "pagination": {
            "total": total,
            "page": page,
            "limit": limit,
            "totalPages": total_pages,
        },
    }


@router.get("/students/{student_id}", response_model=StudentOut)
async def get_student(student_id: int):
    """Retrieve a single student by studentId."""
    _validate_positive_id(student_id)
    col = get_collection()
    student = await col.find_one({"studentId": student_id}, {"_id": 0})
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student with studentId {student_id} not found",
        )
    return student


@router.post("/students", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
async def create_student(payload: StudentCreate):
    """Create a new student record; reject duplicate studentId with 409."""
    col = get_collection()
    existing = await col.find_one({"studentId": payload.studentId}, {"_id": 1})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Student with studentId {payload.studentId} already exists",
        )

    doc = payload.model_dump()
    await col.insert_one(doc)
    doc.pop("_id", None)
    return doc


@router.put("/students/{student_id}", response_model=StudentOut)
async def update_student(student_id: int, payload: StudentUpdate):
    """Update editable fields for an existing student."""
    _validate_positive_id(student_id)
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one editable field must be provided for update",
        )

    col = get_collection()
    updated = await col.find_one_and_update(
        {"studentId": student_id},
        {"$set": updates},
        projection={"_id": 0},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student with studentId {student_id} not found",
        )
    return updated


@router.delete("/students/{student_id}")
async def delete_student(student_id: int):
    """Delete a student by studentId."""
    _validate_positive_id(student_id)
    col = get_collection()
    result = await col.delete_one({"studentId": student_id})
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Student with studentId {student_id} not found",
        )
    return {
        "message": f"Student {student_id} deleted successfully",
        "studentId": student_id,
    }

