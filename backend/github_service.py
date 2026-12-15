import os
import re
from typing import Any
from urllib.parse import urlparse

import httpx

_GITHUB_USERNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")


def extract_github_username(raw_input: str) -> str:
    """Extract and validate a GitHub username from a profile URL or handle."""
    cleaned = raw_input.strip()
    if not cleaned:
        raise ValueError("Invalid GitHub URL or username.")

    if cleaned.startswith(("http://", "https://")):
        parsed = urlparse(cleaned)
        if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
            raise ValueError("Invalid GitHub URL or username.")
        segments = [seg for seg in parsed.path.split("/") if seg]
        if not segments:
            raise ValueError("Invalid GitHub URL or username.")
        username = segments[0]
    else:
        username = cleaned.lstrip("@/")
        if "/" in username:
            username = username.split("/", 1)[0]

    if not _GITHUB_USERNAME_RE.match(username):
        raise ValueError("Invalid GitHub URL or username.")
    return username


async def fetch_public_repos(github_url_or_username: str) -> list[dict[str, Any]]:
    """Fetch public GitHub repositories for a user, strictly excluding private repos."""
    username = extract_github_username(github_url_or_username)
    url = f"https://api.github.com/users/{username}/repos"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "SkillFolio-App",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                url,
                params={
                    "type": "owner",
                    "sort": "updated",
                    "direction": "desc",
                    "per_page": 100,
                },
                headers=headers,
            )
    except httpx.RequestError as exc:
        raise RuntimeError("Unable to reach GitHub API right now.") from exc

    if response.status_code == 404:
        raise LookupError("GitHub user not found.")
    if response.status_code in {403, 429}:
        raise PermissionError("GitHub API rate limit exceeded. Try again later.")
    if response.status_code != 200:
        raise RuntimeError(f"GitHub API returned status {response.status_code}.")

    raw_repos = response.json()
    if not isinstance(raw_repos, list):
        raise RuntimeError("Unexpected response from GitHub API.")

    public_repos: list[dict[str, Any]] = []
    for repo in raw_repos:
        if not isinstance(repo, dict):
            continue
        # Strictly exclude any private repository
        if repo.get("private") is True:
            continue
        is_fork = bool(repo.get("fork", False))
        public_repos.append(
            {
                "repo_id": int(repo["id"]),
                "name": str(repo["name"])[:140],
                "description": (repo.get("description") or "").strip()[:600],
                "url": str(repo["html_url"]),
                "homepage": (repo.get("homepage") or "").strip() or None,
                "language": repo.get("language") or None,
                "topics": list(repo.get("topics") or [])[:8],
                "stars": int(repo.get("stargazers_count", 0)),
                "forks": int(repo.get("forks_count", 0)),
                "is_fork": is_fork,
                "updated_at": repo.get("updated_at"),
                "visible": not is_fork,
            }
        )

    return public_repos

