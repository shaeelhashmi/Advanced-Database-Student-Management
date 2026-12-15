from typing import Literal, Optional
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


class GitHubRepoProject(BaseModel):
    """Represents a public GitHub repository imported into a student portfolio."""

    repo_id: int
    name: str = Field(min_length=1, max_length=140)
    description: str = Field(default="", max_length=600)
    url: str
    homepage: Optional[str] = None
    language: Optional[str] = None
    topics: list[str] = Field(default_factory=list)
    stars: int = Field(default=0, ge=0)
    forks: int = Field(default=0, ge=0)
    is_fork: bool = False
    updated_at: Optional[str] = None
    visible: bool = True


class PortfolioReview(BaseModel):
    """Represents an admin review left on a student portfolio."""

    id: str
    reviewer_id: str
    reviewer_name: str
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=3, max_length=1000)
    created_at: str


class ReviewCreate(BaseModel):
    """Payload for adding an admin review to a portfolio."""

    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=3, max_length=1000)


class DeletePortfolioRequest(BaseModel):
    """Payload requiring an admin review/reason when deleting a portfolio."""

    reason: str = Field(min_length=5, max_length=1000)


class DeletionLogOut(BaseModel):
    """Audit record of a portfolio deleted by an admin."""

    id: str
    student_id: str
    owner_user_id: Optional[str] = None
    student_name: str
    student_email: str
    deleted_by_id: str
    deleted_by_name: str
    reason: str
    prior_reviews_count: int = 0
    deleted_at: str


class RegisterRequest(BaseModel):
    """Payload for registering a new student account."""

    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    """Payload for signing in as a student or admin."""

    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    """Authenticated user summary."""

    id: str
    name: str
    email: str
    role: Literal["student", "admin"]
    portfolio_id: Optional[str] = None
    deletion_notice: Optional[DeletionLogOut] = None


class AuthResponse(BaseModel):
    """JWT authentication response payload."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut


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
    show_github_repos: bool = False
    github_repos: list[GitHubRepoProject] = Field(default_factory=list)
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
    owner_user_id: Optional[str] = None
    reviews: list[PortfolioReview] = Field(default_factory=list)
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

