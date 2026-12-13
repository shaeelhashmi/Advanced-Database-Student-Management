"""Pydantic schemas and field validation for Student documents."""

from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


def _strip_non_empty(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty")
    return cleaned


class StudentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    department: str = Field(..., min_length=1, max_length=60)
    semester: int = Field(..., ge=1, le=8)
    email: EmailStr
    cgpa: float = Field(..., ge=0.0, le=4.0)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _strip_non_empty(v, "name")

    @field_validator("department")
    @classmethod
    def validate_department(cls, v: str) -> str:
        return _strip_non_empty(v, "department")

    @field_validator("cgpa")
    @classmethod
    def round_cgpa(cls, v: float) -> float:
        return round(float(v), 2)


class StudentCreate(StudentBase):
    studentId: int = Field(..., gt=0)


class StudentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    department: Optional[str] = Field(default=None, min_length=1, max_length=60)
    semester: Optional[int] = Field(default=None, ge=1, le=8)
    email: Optional[EmailStr] = None
    cgpa: Optional[float] = Field(default=None, ge=0.0, le=4.0)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _strip_non_empty(v, "name")

    @field_validator("department")
    @classmethod
    def validate_department(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _strip_non_empty(v, "department")

    @field_validator("cgpa")
    @classmethod
    def round_cgpa(cls, v: Optional[float]) -> Optional[float]:
        if v is None:
            return None
        return round(float(v), 2)


class StudentOut(StudentBase):
    studentId: int

