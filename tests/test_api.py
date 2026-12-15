import asyncio
from copy import deepcopy
from types import SimpleNamespace
from typing import Any, Optional

from bson import ObjectId
from fastapi.testclient import TestClient
import pytest

from backend.database import seed_if_empty
from backend.main import app, check_db_health, get_collection


class _FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]):
        self._docs = docs

    async def to_list(self, length: Optional[int] = None) -> list[dict[str, Any]]:
        if length is None:
            return [deepcopy(doc) for doc in self._docs]
        return [deepcopy(doc) for doc in self._docs[:length]]


class FakeCollection:
    """In-memory async collection mimicking Motor's students collection."""

    def __init__(self) -> None:
        self._docs: list[dict[str, Any]] = []

    async def count_documents(self, query: dict[str, Any]) -> int:
        if not query:
            return len(self._docs)
        return sum(1 for doc in self._docs if self._matches(doc, query))

    def find(self, query: Optional[dict[str, Any]] = None) -> _FakeCursor:
        query = query or {}
        matched = [doc for doc in self._docs if self._matches(doc, query)]
        return _FakeCursor(matched)

    async def find_one(self, query: dict[str, Any]) -> Optional[dict[str, Any]]:
        for doc in self._docs:
            if self._matches(doc, query):
                return deepcopy(doc)
        return None

    async def insert_one(self, doc: dict[str, Any]) -> SimpleNamespace:
        stored = deepcopy(doc)
        stored.setdefault("_id", ObjectId())
        self._docs.append(stored)
        return SimpleNamespace(inserted_id=stored["_id"])

    async def insert_many(self, docs: list[dict[str, Any]]) -> SimpleNamespace:
        ids = []
        for doc in docs:
            res = await self.insert_one(doc)
            ids.append(res.inserted_id)
        return SimpleNamespace(inserted_ids=ids)

    async def replace_one(self, query: dict[str, Any], replacement: dict[str, Any]) -> SimpleNamespace:
        for idx, doc in enumerate(self._docs):
            if self._matches(doc, query):
                updated = deepcopy(replacement)
                updated["_id"] = doc["_id"]
                self._docs[idx] = updated
                return SimpleNamespace(matched_count=1, modified_count=1)
        return SimpleNamespace(matched_count=0, modified_count=0)

    async def delete_one(self, query: dict[str, Any]) -> SimpleNamespace:
        for idx, doc in enumerate(self._docs):
            if self._matches(doc, query):
                del self._docs[idx]
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)

    @staticmethod
    def _matches(doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for key, value in query.items():
            if doc.get(key) != value:
                return False
        return True


@pytest.fixture()
def client():
    fake_col = FakeCollection()
    asyncio.run(seed_if_empty(fake_col))

    app.dependency_overrides[get_collection] = lambda: fake_col
    app.dependency_overrides[check_db_health] = lambda: True

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_health_check(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "connected"}


def test_list_seeded_students(client: TestClient):
    res = client.get("/api/students")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 6
    assert all("id" in s and "skills" in s for s in data)


def test_filter_students(client: TestClient):
    # Search query
    res_q = client.get("/api/students", params={"q": "Aisha"})
    assert res_q.status_code == 200
    assert [s["name"] for s in res_q.json()] == ["Aisha Khan"]

    # Combined category + min_proficiency
    res_cat = client.get(
        "/api/students",
        params={"category": "DevOps", "min_proficiency": 5},
    )
    assert res_cat.status_code == 200
    assert [s["name"] for s in res_cat.json()] == ["Liam O'Connor"]

    # Academic year
    res_yr = client.get("/api/students", params={"year": "Graduate"})
    assert res_yr.status_code == 200
    assert [s["name"] for s in res_yr.json()] == ["Mateo Alvarez"]


def test_crud_lifecycle(client: TestClient):
    payload = {
        "name": "Nadia Patel",
        "email": "nadia.patel@university.edu",
        "major": "Cybersecurity",
        "year": "Senior",
        "avatar_color": "#059669",
        "bio": "Security engineer focused on threat modeling and cloud hardening.",
        "github_url": "https://github.com/nadia-sec",
        "linkedin_url": None,
        "portfolio_url": None,
        "skills": [
            {"name": "Python", "category": "Backend", "proficiency": 5},
            {"name": "Docker", "category": "DevOps", "proficiency": 4},
        ],
        "projects": [
            {
                "title": "AuditTrail",
                "description": "Container vulnerability scanner for CI.",
                "tech_stack": ["Python", "Docker"],
                "url": "https://github.com/nadia-sec/audittrail",
            }
        ],
        "certifications": [
            {
                "name": "CompTIA Security+",
                "issuer": "CompTIA",
                "year": 2025,
                "credential_id": "SEC-9912",
            }
        ],
    }

    # Create
    create_res = client.post("/api/students", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    student_id = created["id"]
    assert created["name"] == "Nadia Patel"

    # Read
    get_res = client.get(f"/api/students/{student_id}")
    assert get_res.status_code == 200
    assert get_res.json()["email"] == "nadia.patel@university.edu"

    # Update
    payload["year"] = "Graduate"
    payload["skills"].append({"name": "Terraform", "category": "DevOps", "proficiency": 4})
    put_res = client.put(f"/api/students/{student_id}", json=payload)
    assert put_res.status_code == 200
    assert put_res.json()["year"] == "Graduate"
    assert len(put_res.json()["skills"]) == 3

    # Delete
    del_res = client.delete(f"/api/students/{student_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    # Verify deleted
    missing_res = client.get(f"/api/students/{student_id}")
    assert missing_res.status_code == 404


def test_invalid_and_missing_ids(client: TestClient):
    bad_res = client.get("/api/students/not-an-object-id")
    assert bad_res.status_code == 400

    missing_res = client.get(f"/api/students/{ObjectId()}")
    assert missing_res.status_code == 404


def test_cohort_stats(client: TestClient):
    res = client.get("/api/stats")
    assert res.status_code == 200
    stats = res.json()
    assert stats["total_students"] == 6
    assert stats["total_skills"] == 30
    assert stats["avg_proficiency"] > 0
    assert stats["top_category"] in {"Backend", "Frontend", "Data & AI", "DevOps", "Design", "Mobile"}
    assert len(stats["top_skills"]) > 0

