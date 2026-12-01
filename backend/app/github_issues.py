"""Fetch closed issues from the GitHub REST API. These are the ticket history."""

from collections.abc import Iterator

import httpx

API_URL = "https://api.github.com"
PER_PAGE = 100  # GitHub's maximum page size, so we make as few calls as possible


def fetch_closed_issues(
    repo: str,
    token: str | None = None,
    max_issues: int = 5000,
    created_after: str | None = None,
) -> Iterator[dict]:
    """Yield closed issues of `repo` ("owner/name"), newest first.

    Stops at `max_issues`, or at the first item created before `created_after` (YYYY-MM-DD).
    """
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
                # Results are sorted by creation date, so the first item older than the
                # window means everything after it is older too. ISO dates compare as text.
                if created_after and item["created_at"][:10] < created_after:
                    return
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
        "title": _text(item["title"]),
        "body": _text(item["body"] or ""),  # GitHub sends null for an empty description
        "labels": [label["name"] for label in item["labels"]],
        "comments": item["comments"],  # how many comments; the comments themselves come later
        # Why it was closed: "completed", "not_planned" or "duplicate" (null on old issues).
        "state_reason": item.get("state_reason"),
        "created_at": item["created_at"],
        "closed_at": item["closed_at"],
        "url": item["html_url"],
    }


def _text(value: str) -> str:
    """Postgres text columns cannot hold NUL bytes, and a few issues contain them (pasted binary)."""
    return value.replace("\x00", "")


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
