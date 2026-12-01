"""Fetch closed issues from the GitHub REST API. These are the ticket history."""

from collections.abc import Iterator

import httpx

API_URL = "https://api.github.com"
PER_PAGE = 100  # GitHub's maximum page size, so we make as few calls as possible


def fetch_closed_issues(
    repo: str, token: str | None = None, max_issues: int = 200
) -> Iterator[dict]:
    """Yield up to `max_issues` closed issues of `repo` ("owner/name"), newest first."""
    count = 0
    page = 1
    with httpx.Client(headers=github_headers(token), timeout=30) as client:
        while count < max_issues:
            response = client.get(
                f"{API_URL}/repos/{repo}/issues",
                params={
                    "state": "closed",
                    "sort": "created",
                    "direction": "desc",
                    "per_page": PER_PAGE,
                    "page": page,
                },
            )
            raise_for_status(response)

            items = response.json()
            if not items:  # no more pages
                return

            for item in items:
                # This endpoint returns pull requests too. They are not tickets, so skip them.
                if "pull_request" in item:
                    continue
                yield _simplify(item)
                count += 1
                if count >= max_issues:
                    return
            page += 1


def _simplify(item: dict) -> dict:
    """Keep only the fields we need from the raw GitHub issue."""
    return {
        "number": item["number"],
        "title": item["title"],
        "body": item["body"] or "",  # GitHub sends null for an empty description
        "labels": [label["name"] for label in item["labels"]],
        "comments": item["comments"],  # how many comments; the comments themselves come later
        "created_at": item["created_at"],
        "closed_at": item["closed_at"],
        "url": item["html_url"],
    }


def github_headers(token: str | None) -> dict:
    """Headers for every GitHub API call. The token is optional but raises the rate limit."""
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def raise_for_status(response: httpx.Response) -> None:
    """Fail with a readable message when GitHub's rate limit is hit."""
    if response.status_code in (403, 429) and response.headers.get("x-ratelimit-remaining") == "0":
        raise RuntimeError(
            "GitHub rate limit reached. Set GITHUB_TOKEN in .env, or wait until "
            f"the limit resets (epoch time {response.headers.get('x-ratelimit-reset')})."
        )
    response.raise_for_status()
