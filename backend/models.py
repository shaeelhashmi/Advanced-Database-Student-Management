from typing import Optional
from pydantic import BaseModel, Field

SKILL_CATEGORIES = [
    "Frontend",
    "Backend",
    "Data & AI",
    "DevOps",
    "Design",
    "Mobile",
]


class Skill(BaseModel):
    """Represents a single technical or design skill with proficiency rating."""

    name: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=40)
    proficiency: int = Field(ge=1, le=5)


class Project(BaseModel):
    """Represents a portfolio project built by a student."""

    title: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=600)
    tech_stack: list[str] = Field(default_factory=list)
    url: Optional[str] = None


class Certification(BaseModel):
    """Represents an earned certification or credential."""

    name: str = Field(min_length=1, max_length=140)
    issuer: str = Field(min_length=1, max_length=100)
    year: int = Field(ge=1990, le=2100)
    credential_id: Optional[str] = None


class StudentBase(BaseModel):
    """Shared student fields for creation and updates."""

    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=160)
    major: str = Field(min_length=1, max_length=120)
    year: str = Field(min_length=1, max_length=40)
    avatar_color: str = Field(default="#4f46e5", max_length=20)
    bio: str = Field(min_length=1, max_length=1000)
    github_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    skills: list[Skill] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)


class StudentCreate(StudentBase):
    """Payload for creating a new student portfolio."""


class StudentUpdate(StudentBase):
    """Payload for updating an existing student portfolio."""


class StudentOut(StudentBase):
    """Serialized student portfolio returned by the API."""

    id: str
    created_at: str


class CategoryStat(BaseModel):
    """Aggregated skill statistics for a single category."""

    category: str
    count: int
    avg_proficiency: float


class TopSkillStat(BaseModel):
    """Aggregated statistics for a popular skill across the cohort."""

    name: str
    count: int
    avg_proficiency: float


class CohortStats(BaseModel):
    """Cohort-wide analytics summary."""

    total_students: int
    total_skills: int
    avg_proficiency: float
    top_category: Optional[str] = None
    categories: list[CategoryStat] = Field(default_factory=list)
    top_skills: list[TopSkillStat] = Field(default_factory=list)

