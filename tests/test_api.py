import asyncio
from copy import deepcopy
from types import SimpleNamespace
from typing import Any, Optional
from unittest.mock import AsyncMock, patch

from bson import ObjectId
from fastapi.testclient import TestClient
import pytest

from backend.database import seed_admin_if_missing, seed_if_empty
from backend.github_service import extract_github_username, fetch_public_repos
from backend.main import (
    app,
    check_db_health,
    get_collection,
    get_deletion_logs_col,
    get_github_fetcher,
    get_users_col,
)


class _FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]):
        self._docs = docs

    async def to_list(self, length: Optional[int] = None) -> list[dict[str, Any]]:
        if length is None:
            return [deepcopy(doc) for doc in self._docs]
        return [deepcopy(doc) for doc in self._docs[:length]]


class FakeCollection:
    """In-memory async collection mimicking Motor's collection interface."""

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


SAMPLE_GITHUB_REPOS = [
    {
        "repo_id": 101,
        "name": "campus-tracker",
        "description": "Public campus tracker app",
        "url": "https://github.com/nadia-sec/campus-tracker",
        "homepage": None,
        "language": "Python",
        "topics": ["fastapi", "mongodb"],
        "stars": 14,
        "forks": 2,
        "is_fork": False,
        "updated_at": "2026-12-01T10:00:00Z",
        "visible": True,
    },
    {
        "repo_id": 102,
        "name": "forked-demo",
        "description": "Forked experiment",
        "url": "https://github.com/nadia-sec/forked-demo",
        "homepage": None,
        "language": "JavaScript",
        "topics": [],
        "stars": 1,
        "forks": 0,
        "is_fork": True,
        "updated_at": "2026-11-20T10:00:00Z",
        "visible": False,
    },
]


async def _fake_github_fetcher(github_url: str) -> list[dict[str, Any]]:
    extract_github_username(github_url)
    return deepcopy(SAMPLE_GITHUB_REPOS)


@pytest.fixture()
def client():
    students_col = FakeCollection()
    users_col = FakeCollection()
    logs_col = FakeCollection()
    asyncio.run(seed_if_empty(students_col))
    asyncio.run(seed_admin_if_missing(users_col))

    app.dependency_overrides[get_collection] = lambda: students_col
    app.dependency_overrides[get_users_col] = lambda: users_col
    app.dependency_overrides[get_deletion_logs_col] = lambda: logs_col
    app.dependency_overrides[check_db_health] = lambda: True
    app.dependency_overrides[get_github_fetcher] = lambda: _fake_github_fetcher

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _sample_portfolio(email: str = "nadia.patel@university.edu") -> dict[str, Any]:
    return {
        "name": "Nadia Patel",
        "email": email,
        "major": "Cybersecurity",
        "year": "Senior",
        "avatar_color": "#059669",
        "bio": "Security engineer focused on threat modeling and cloud hardening.",
        "github_url": "https://github.com/nadia-sec",
        "linkedin_url": None,
        "portfolio_url": None,
        "show_github_repos": False,
        "github_repos": [],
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


def _register_student(client: TestClient, name: str, email: str, password: str = "Password123") -> dict[str, Any]:
    res = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert res.status_code == 201
    return res.json()


def _login(client: TestClient, email: str, password: str) -> dict[str, Any]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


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
    res_q = client.get("/api/students", params={"q": "Aisha"})
    assert res_q.status_code == 200
    assert [s["name"] for s in res_q.json()] == ["Aisha Khan"]

    res_cat = client.get(
        "/api/students",
        params={"category": "DevOps", "min_proficiency": 5},
    )
    assert res_cat.status_code == 200
    assert [s["name"] for s in res_cat.json()] == ["Liam O'Connor"]

    res_yr = client.get("/api/students", params={"year": "Graduate"})
    assert res_yr.status_code == 200
    assert [s["name"] for s in res_yr.json()] == ["Mateo Alvarez"]


def test_auth_register_login_and_me(client: TestClient):
    auth = _register_student(client, "Nadia Patel", "Nadia.Patel@university.edu")
    assert auth["user"]["role"] == "student"
    assert auth["user"]["email"] == "nadia.patel@university.edu"

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"name": "Nadia 2", "email": "nadia.patel@university.edu", "password": "Password123"},
    )
    assert dup.status_code == 409

    # Bad password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "nadia.patel@university.edu", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Valid login + /api/auth/me
    logged = _login(client, "nadia.patel@university.edu", "Password123")
    me = client.get("/api/auth/me", headers=_auth_header(logged["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "nadia.patel@university.edu"


def test_rbac_student_ownership_and_admin_restrictions(client: TestClient):
    # Guest blocked from creating
    guest_create = client.post("/api/students", json=_sample_portfolio())
    assert guest_create.status_code == 401

    # Student 1 creates one portfolio
    s1 = _register_student(client, "Nadia Patel", "nadia.patel@university.edu")
    s1_headers = _auth_header(s1["access_token"])
    create_res = client.post("/api/students", json=_sample_portfolio(), headers=s1_headers)
    assert create_res.status_code == 201
    portfolio_id = create_res.json()["id"]
    assert create_res.json()["owner_user_id"] == s1["user"]["id"]

    # Second portfolio by same student rejected
    second_res = client.post("/api/students", json=_sample_portfolio(), headers=s1_headers)
    assert second_res.status_code == 409

    # Student 1 can edit own portfolio
    updated_payload = _sample_portfolio()
    updated_payload["year"] = "Graduate"
    put_res = client.put(f"/api/students/{portfolio_id}", json=updated_payload, headers=s1_headers)
    assert put_res.status_code == 200
    assert put_res.json()["year"] == "Graduate"

    # Student 2 cannot edit or delete Student 1's portfolio
    s2 = _register_student(client, "Omar Farooq", "omar@university.edu")
    s2_headers = _auth_header(s2["access_token"])
    assert client.put(f"/api/students/{portfolio_id}", json=updated_payload, headers=s2_headers).status_code == 403
    assert client.request(
        "DELETE",
        f"/api/students/{portfolio_id}",
        json={"reason": "Trying to delete"},
        headers=s2_headers,
    ).status_code == 403

    # Admin cannot create or edit portfolios
    admin = _login(client, "shaeel", "admin123")
    admin_headers = _auth_header(admin["access_token"])
    assert client.post("/api/students", json=_sample_portfolio("x@y.edu"), headers=admin_headers).status_code == 403
    assert client.put(f"/api/students/{portfolio_id}", json=updated_payload, headers=admin_headers).status_code == 403


def test_admin_reviews_and_required_reason_deletion(client: TestClient):
    s1 = _register_student(client, "Nadia Patel", "nadia.patel@university.edu")
    s1_headers = _auth_header(s1["access_token"])
    portfolio_id = client.post("/api/students", json=_sample_portfolio(), headers=s1_headers).json()["id"]

    admin = _login(client, "shaeel", "admin123")
    admin_headers = _auth_header(admin["access_token"])

    # Student cannot add reviews
    assert (
        client.post(
            f"/api/students/{portfolio_id}/reviews",
            json={"rating": 5, "comment": "Self praise"},
            headers=s1_headers,
        ).status_code
        == 403
    )

    # Admin adds a review
    rev_res = client.post(
        f"/api/students/{portfolio_id}/reviews",
        json={"rating": 4, "comment": "Well-structured projects and clear skills."},
        headers=admin_headers,
    )
    assert rev_res.status_code == 201
    reviews = rev_res.json()["reviews"]
    assert len(reviews) == 1
    review_id = reviews[0]["id"]

    # Student PUT preserves admin reviews
    put_payload = _sample_portfolio()
    put_payload["bio"] = "Updated bio after review."
    put_res = client.put(f"/api/students/{portfolio_id}", json=put_payload, headers=s1_headers)
    assert put_res.status_code == 200
    assert len(put_res.json()["reviews"]) == 1

    # Admin deletes review
    del_rev = client.delete(
        f"/api/students/{portfolio_id}/reviews/{review_id}",
        headers=admin_headers,
    )
    assert del_rev.status_code == 200
    assert del_rev.json()["reviews"] == []

    # Admin delete without valid reason fails (422)
    bad_del = client.request(
        "DELETE",
        f"/api/students/{portfolio_id}",
        json={"reason": "no"},
        headers=admin_headers,
    )
    assert bad_del.status_code == 422

    # Admin delete with valid reason succeeds and records audit log
    ok_del = client.request(
        "DELETE",
        f"/api/students/{portfolio_id}",
        json={"reason": "Portfolio contained placeholder test data."},
        headers=admin_headers,
    )
    assert ok_del.status_code == 200
    assert ok_del.json()["deleted"] is True
    assert ok_del.json()["log"]["reason"] == "Portfolio contained placeholder test data."

    # Portfolio is gone
    assert client.get(f"/api/students/{portfolio_id}").status_code == 404

    # Audit log lists deletion
    logs_res = client.get("/api/admin/deletion-logs", headers=admin_headers)
    assert logs_res.status_code == 200
    assert len(logs_res.json()) == 1
    assert logs_res.json()[0]["student_name"] == "Nadia Patel"

    # Student sees deletion notice on /api/auth/me and can recreate portfolio
    me_res = client.get("/api/auth/me", headers=s1_headers)
    assert me_res.status_code == 200
    assert me_res.json()["portfolio_id"] is None
    assert me_res.json()["deletion_notice"]["reason"] == "Portfolio contained placeholder test data."

    recreate = client.post("/api/students", json=_sample_portfolio(), headers=s1_headers)
    assert recreate.status_code == 201


def test_github_public_repo_sync_and_visibility(client: TestClient):
    # Username extraction validation
    assert extract_github_username("https://github.com/octocat") == "octocat"
    assert extract_github_username("octocat") == "octocat"
    with pytest.raises(ValueError):
        extract_github_username("https://evil.example.com/octocat")

    s1 = _register_student(client, "Nadia Patel", "nadia.patel@university.edu")
    s1_headers = _auth_header(s1["access_token"])

    # Fetch public repos via backend endpoint
    gh_res = client.get(
        "/api/github/repos",
        params={"github_url": "https://github.com/nadia-sec"},
        headers=s1_headers,
    )
    assert gh_res.status_code == 200
    repos = gh_res.json()
    assert len(repos) == 2

    # Save with show_github_repos=True and mixed visibility (101 visible, 102 hidden)
    payload = _sample_portfolio()
    payload["show_github_repos"] = True
    payload["github_repos"] = repos
    created = client.post("/api/students", json=payload, headers=s1_headers).json()
    pid = created["id"]

    # Owner sees all repos via /api/me/portfolio and /api/students/{id}
    assert len(client.get("/api/me/portfolio", headers=s1_headers).json()["github_repos"]) == 2
    assert len(client.get(f"/api/students/{pid}", headers=s1_headers).json()["github_repos"]) == 2

    # Guest only sees visible=True repo
    guest_view = client.get(f"/api/students/{pid}").json()
    assert [r["name"] for r in guest_view["github_repos"]] == ["campus-tracker"]

    # When show_github_repos=False, guest sees [] while owner still retains stored list
    payload["show_github_repos"] = False
    client.put(f"/api/students/{pid}", json=payload, headers=s1_headers)
    assert client.get(f"/api/students/{pid}").json()["github_repos"] == []
    assert len(client.get("/api/me/portfolio", headers=s1_headers).json()["github_repos"]) == 2


def test_fetch_public_repos_excludes_private():
    mock_response = SimpleNamespace(
        status_code=200,
        json=lambda: [
            {"id": 1, "name": "public-app", "html_url": "https://github.com/u/public-app", "private": False, "fork": False},
            {"id": 2, "name": "secret-repo", "html_url": "https://github.com/u/secret-repo", "private": True, "fork": False},
        ],
    )
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.get = AsyncMock(return_value=mock_response)

    with patch("backend.github_service.httpx.AsyncClient", return_value=mock_client):
        result = asyncio.run(fetch_public_repos("https://github.com/u"))

    assert [r["name"] for r in result] == ["public-app"]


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
