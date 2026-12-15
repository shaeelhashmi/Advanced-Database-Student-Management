from datetime import datetime, timezone
import logging
import os
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection, AsyncIOMotorDatabase

try:
    from .auth import hash_password, normalize_email
except ImportError:
    from auth import hash_password, normalize_email

logger = logging.getLogger(__name__)

# Load backend/.env if present (local development)
_ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH)

_client: Optional[AsyncIOMotorClient] = None
_database: Optional[AsyncIOMotorDatabase] = None

SEED_STUDENTS: list[dict[str, Any]] = [
    {
        "name": "Aisha Khan",
        "email": "aisha.khan@university.edu",
        "major": "Computer Science",
        "year": "Senior",
        "avatar_color": "#4f46e5",
        "bio": "Full-stack engineer focused on distributed systems, accessible interfaces, and developer tooling.",
        "github_url": "https://github.com/aishakhan-dev",
        "linkedin_url": "https://linkedin.com/in/aishakhan-dev",
        "portfolio_url": "https://aishakhan.dev",
        "skills": [
            {"name": "TypeScript", "category": "Frontend", "proficiency": 5},
            {"name": "React", "category": "Frontend", "proficiency": 5},
            {"name": "FastAPI", "category": "Backend", "proficiency": 4},
            {"name": "MongoDB", "category": "Backend", "proficiency": 4},
            {"name": "Docker", "category": "DevOps", "proficiency": 4},
        ],
        "projects": [
            {
                "title": "PulseBoard Analytics",
                "description": "Real-time campus event telemetry dashboard with role-based filtering and WebSocket live updates.",
                "tech_stack": ["React", "TypeScript", "FastAPI", "MongoDB"],
                "url": "https://github.com/aishakhan-dev/pulseboard",
            },
            {
                "title": "SchemaLint CLI",
                "description": "Zero-dependency OpenAPI and JSON Schema validator for CI pipelines.",
                "tech_stack": ["Python", "Docker", "GitHub Actions"],
                "url": "https://github.com/aishakhan-dev/schemalint",
            },
        ],
        "certifications": [
            {
                "name": "AWS Certified Developer – Associate",
                "issuer": "Amazon Web Services",
                "year": 2025,
                "credential_id": "AWS-DEV-94821",
            },
            {
                "name": "MongoDB Associate Developer",
                "issuer": "MongoDB University",
                "year": 2025,
                "credential_id": "MDB-2025-4410",
            },
        ],
    },
    {
        "name": "Mateo Alvarez",
        "email": "mateo.alvarez@university.edu",
        "major": "Data Science & AI",
        "year": "Graduate",
        "avatar_color": "#0d9488",
        "bio": "ML researcher building interpretable NLP pipelines, vector retrieval engines, and reproducible evaluation harnesses.",
        "github_url": "https://github.com/mateo-ml",
        "linkedin_url": "https://linkedin.com/in/mateo-alvarez-ai",
        "portfolio_url": None,
        "skills": [
            {"name": "Python", "category": "Data & AI", "proficiency": 5},
            {"name": "PyTorch", "category": "Data & AI", "proficiency": 5},
            {"name": "SQL", "category": "Backend", "proficiency": 4},
            {"name": "FastAPI", "category": "Backend", "proficiency": 4},
            {"name": "Kubernetes", "category": "DevOps", "proficiency": 3},
        ],
        "projects": [
            {
                "title": "ScholarRAG",
                "description": "Hybrid BM25 + dense vector search assistant for indexing 40,000 academic PDFs with citation grounding.",
                "tech_stack": ["Python", "PyTorch", "FastAPI", "FAISS"],
                "url": "https://github.com/mateo-ml/scholarrag",
            },
            {
                "title": "DriftWatch",
                "description": "Automated embedding drift monitor with weekly Slack digests and Kolmogorov-Smirnov alerts.",
                "tech_stack": ["Python", "Scikit-learn", "Docker"],
                "url": None,
            },
        ],
        "certifications": [
            {
                "name": "DeepLearning.AI TensorFlow Developer",
                "issuer": "Coursera / DeepLearning.AI",
                "year": 2024,
                "credential_id": "DLAI-TF-7712",
            }
        ],
    },
    {
        "name": "Priya Nair",
        "email": "priya.nair@university.edu",
        "major": "Human-Computer Interaction",
        "year": "Junior",
        "avatar_color": "#e11d48",
        "bio": "Product designer and frontend engineer crafting design systems, motion micro-interactions, and WCAG AA interfaces.",
        "github_url": "https://github.com/priyanair-ui",
        "linkedin_url": "https://linkedin.com/in/priyanair-hci",
        "portfolio_url": "https://priyanair.design",
        "skills": [
            {"name": "Figma", "category": "Design", "proficiency": 5},
            {"name": "Design Systems", "category": "Design", "proficiency": 5},
            {"name": "CSS / Tailwind", "category": "Frontend", "proficiency": 5},
            {"name": "JavaScript", "category": "Frontend", "proficiency": 4},
            {"name": "React Native", "category": "Mobile", "proficiency": 3},
        ],
        "projects": [
            {
                "title": "Aura Token Studio",
                "description": "Interactive color contrast and typography scale generator exporting CSS variables and Figma tokens.",
                "tech_stack": ["JavaScript", "CSS", "Figma Plugin API"],
                "url": "https://github.com/priyanair-ui/aura-tokens",
            },
            {
                "title": "Wayfinder Campus Map",
                "description": "Accessible mobile-first campus navigation prototype with step-free routing.",
                "tech_stack": ["React Native", "Figma", "Mapbox"],
                "url": None,
            },
        ],
        "certifications": [
            {
                "name": "Google UX Design Professional Certificate",
                "issuer": "Google",
                "year": 2025,
                "credential_id": "GUX-55902",
            }
        ],
    },
    {
        "name": "Liam O'Connor",
        "email": "liam.oconnor@university.edu",
        "major": "Software Engineering",
        "year": "Senior",
        "avatar_color": "#d97706",
        "bio": "Cloud infrastructure and backend engineer passionate about resilient microservices, observability, and GitOps.",
        "github_url": "https://github.com/liam-cloud",
        "linkedin_url": "https://linkedin.com/in/liamoconnor-se",
        "portfolio_url": None,
        "skills": [
            {"name": "Go", "category": "Backend", "proficiency": 5},
            {"name": "Docker", "category": "DevOps", "proficiency": 5},
            {"name": "Kubernetes", "category": "DevOps", "proficiency": 4},
            {"name": "Terraform", "category": "DevOps", "proficiency": 4},
            {"name": "PostgreSQL", "category": "Backend", "proficiency": 4},
        ],
        "projects": [
            {
                "title": "KubePulse Exporter",
                "description": "Lightweight Prometheus exporter tracking pod restart anomalies and memory pressure.",
                "tech_stack": ["Go", "Kubernetes", "Prometheus"],
                "url": "https://github.com/liam-cloud/kubepulse",
            },
            {
                "title": "ZeroDowntime Migrator",
                "description": "Blue-green schema migration runner with automatic rollback hooks.",
                "tech_stack": ["Go", "PostgreSQL", "Docker"],
                "url": "https://github.com/liam-cloud/zdm",
            },
        ],
        "certifications": [
            {
                "name": "Certified Kubernetes Administrator (CKA)",
                "issuer": "CNCF",
                "year": 2025,
                "credential_id": "LF-CKA-31094",
            }
        ],
    },
    {
        "name": "Sofia Chen",
        "email": "sofia.chen@university.edu",
        "major": "Mobile & Embedded Systems",
        "year": "Junior",
        "avatar_color": "#7c3aed",
        "bio": "Cross-platform mobile developer building offline-first health and study companions with smooth native animations.",
        "github_url": "https://github.com/sofiachen-mobile",
        "linkedin_url": "https://linkedin.com/in/sofiachen-dev",
        "portfolio_url": "https://sofiachen.io",
        "skills": [
            {"name": "SwiftUI", "category": "Mobile", "proficiency": 5},
            {"name": "Flutter", "category": "Mobile", "proficiency": 4},
            {"name": "TypeScript", "category": "Frontend", "proficiency": 4},
            {"name": "Node.js", "category": "Backend", "proficiency": 3},
            {"name": "UI Prototyping", "category": "Design", "proficiency": 4},
        ],
        "projects": [
            {
                "title": "FocusLoop iOS",
                "description": "Offline-first spaced-repetition study timer with Live Activities and iCloud sync.",
                "tech_stack": ["SwiftUI", "CloudKit", "WidgetKit"],
                "url": "https://github.com/sofiachen-mobile/focusloop",
            }
        ],
        "certifications": [
            {
                "name": "Apple App Development with Swift",
                "issuer": "Certiport / Apple",
                "year": 2024,
                "credential_id": "AAPL-SW-8821",
            }
        ],
    },
    {
        "name": "Zainab Al-Mansoor",
        "email": "zainab.almansoor@university.edu",
        "major": "Computer Engineering",
        "year": "Sophomore",
        "avatar_color": "#0284c7",
        "bio": "Curious builder exploring full-stack web apps, computer vision edge inference, and clean API architecture.",
        "github_url": "https://github.com/zainab-ce",
        "linkedin_url": None,
        "portfolio_url": None,
        "skills": [
            {"name": "Python", "category": "Data & AI", "proficiency": 4},
            {"name": "OpenCV", "category": "Data & AI", "proficiency": 3},
            {"name": "HTML / CSS", "category": "Frontend", "proficiency": 4},
            {"name": "FastAPI", "category": "Backend", "proficiency": 3},
            {"name": "Git & CI/CD", "category": "DevOps", "proficiency": 4},
        ],
        "projects": [
            {
                "title": "LabScan OCR",
                "description": "Handwritten whiteboard equation scanner converting lab notes into LaTeX snippets.",
                "tech_stack": ["Python", "OpenCV", "FastAPI"],
                "url": "https://github.com/zainab-ce/labscan",
            }
        ],
        "certifications": [
            {
                "name": "Postman API Fundamentals Student Expert",
                "issuer": "Postman",
                "year": 2025,
                "credential_id": "PM-EXP-11402",
            }
        ],
    },
]


def serialize_student(doc: dict[str, Any], include_hidden_repos: bool = False) -> dict[str, Any]:
    """Convert a MongoDB student document into an API-ready dictionary."""
    show_github_repos = bool(doc.get("show_github_repos", False))
    raw_repos = doc.get("github_repos", [])
    if include_hidden_repos:
        exposed_repos = raw_repos
    elif show_github_repos:
        exposed_repos = [repo for repo in raw_repos if repo.get("visible", True)]
    else:
        exposed_repos = []

    return {
        "id": str(doc["_id"]),
        "owner_user_id": doc.get("owner_user_id"),
        "name": doc["name"],
        "email": doc["email"],
        "major": doc["major"],
        "year": doc["year"],
        "avatar_color": doc.get("avatar_color", "#4f46e5"),
        "bio": doc["bio"],
        "github_url": doc.get("github_url"),
        "linkedin_url": doc.get("linkedin_url"),
        "portfolio_url": doc.get("portfolio_url"),
        "show_github_repos": show_github_repos,
        "github_repos": exposed_repos,
        "skills": doc.get("skills", []),
        "projects": doc.get("projects", []),
        "certifications": doc.get("certifications", []),
        "reviews": doc.get("reviews", []),
        "created_at": doc.get("created_at", ""),
    }


def serialize_user(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert a MongoDB user document into an API-ready dictionary."""
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "email": doc["email"],
        "role": doc["role"],
    }


def serialize_deletion_log(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert a MongoDB deletion log document into an API-ready dictionary."""
    return {
        "id": str(doc["_id"]),
        "student_id": doc["student_id"],
        "owner_user_id": doc.get("owner_user_id"),
        "student_name": doc["student_name"],
        "student_email": doc["student_email"],
        "deleted_by_id": doc["deleted_by_id"],
        "deleted_by_name": doc["deleted_by_name"],
        "reason": doc["reason"],
        "prior_reviews_count": int(doc.get("prior_reviews_count", 0)),
        "deleted_at": doc.get("deleted_at", ""),
    }


async def connect_db() -> None:
    """Initialize the Motor client and database reference."""
    global _client, _database
    uri = os.getenv("MONGODB_URI", "").strip()
    db_name = os.getenv("MONGODB_DB", "student_portfolio").strip() or "student_portfolio"

    if not uri:
        logger.warning("MONGODB_URI is not set; database connection skipped until configured.")
        return

    _client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=5000)
    _database = _client[db_name]
    await seed_if_empty(_database["students"])
    try:
        await _database["users"].create_index("email", unique=True)
    except Exception as exc:
        logger.warning("Could not ensure unique index on users.email: %s", exc)
    await seed_admin_if_missing(_database["users"])


async def close_db() -> None:
    """Close the Motor client connection."""
    global _client, _database
    if _client is not None:
        _client.close()
    _client = None
    _database = None


def get_database() -> Optional[AsyncIOMotorDatabase]:
    """Return the active Motor database instance."""
    return _database


def get_students_collection() -> AsyncIOMotorCollection:
    """Return the `students` collection or raise if DB is unconfigured."""
    if _database is None:
        raise RuntimeError("Database is not connected. Set MONGODB_URI in backend/.env.")
    return _database["students"]


def get_users_collection() -> AsyncIOMotorCollection:
    """Return the `users` collection or raise if DB is unconfigured."""
    if _database is None:
        raise RuntimeError("Database is not connected. Set MONGODB_URI in backend/.env.")
    return _database["users"]


def get_deletion_logs_collection() -> AsyncIOMotorCollection:
    """Return the `deletion_logs` collection or raise if DB is unconfigured."""
    if _database is None:
        raise RuntimeError("Database is not connected. Set MONGODB_URI in backend/.env.")
    return _database["deletion_logs"]


async def ping_db() -> bool:
    """Verify MongoDB Atlas connectivity."""
    if _database is None:
        return False
    await _database.command("ping")
    return True


async def seed_if_empty(collection: Any) -> int:
    """Insert initial sample students if the collection is empty."""
    existing_count = await collection.count_documents({})
    if existing_count > 0:
        return 0

    now = datetime.now(timezone.utc)
    docs = []
    for index, student in enumerate(SEED_STUDENTS):
        doc = {
            **student,
            # Offset timestamps by seconds so default newest-first order is deterministic
            "created_at": datetime.fromtimestamp(
                now.timestamp() - index * 60, tz=timezone.utc
            ).isoformat(),
        }
        docs.append(doc)

    if docs:
        await collection.insert_many(docs)
    return len(docs)


async def seed_admin_if_missing(users_collection: Any) -> bool:
    """Ensure a default admin account exists from environment configuration."""
    admin_email = normalize_email(os.getenv("ADMIN_EMAIL", "shaeel"))
    admin_password = os.getenv("ADMIN_PASSWORD", "admin123")
    admin_name = os.getenv("ADMIN_NAME", "Portfolio Admin").strip() or "Portfolio Admin"

    existing = await users_collection.find_one({"email": admin_email})
    if existing is not None:
        return False

    await users_collection.insert_one(
        {
            "name": admin_name,
            "email": admin_email,
            "password_hash": hash_password(admin_password),
            "role": "admin",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return True

