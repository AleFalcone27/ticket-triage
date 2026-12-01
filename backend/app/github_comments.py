"""Fetch the comments of GitHub issues. This is where the answer to a ticket usually is."""

from collections.abc import Iterable, Iterator

import httpx

from app.github_issues import API_URL, PER_PAGE, github_headers, raise_for_status


def fetch_issue_comments(
    repo: str, numbers: Iterable[int], token: str | None = None
) -> Iterator[tuple[int, list[dict]]]:
    """For each issue number, yield (number, its comments in chronological order)."""
    with httpx.Client(headers=github_headers(token), timeout=30) as client:
        for number in numbers:
            comments = []
            page = 1
            while True:
                response = client.get(
                    f"{API_URL}/repos/{repo}/issues/{number}/comments",
                    params={"per_page": PER_PAGE, "page": page},
                )
                raise_for_status(response)
                items = response.json()
                comments += [_simplify(item) for item in items]
                if len(items) < PER_PAGE:  # a short page is the last page
                    break
                page += 1
            yield number, comments


# A person with at least this many commits in the repository counts as a maintainer.
# GitHub's own label is not enough: some team members, like hinthornw, show up as
# CONTRIBUTOR because their organisation membership is private.
MIN_COMMITS = 20
PROJECT_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR"}


def fetch_maintainers(repo: str, token: str | None = None) -> set[str]:
    """Logins of the people who work on the project: the repository's main committers."""
    response = httpx.get(
        f"{API_URL}/repos/{repo}/contributors",
        params={"per_page": PER_PAGE},  # sorted by commits, so the first page is enough
        headers=github_headers(token),
        timeout=30,
    )
    raise_for_status(response)
    return {
        person["login"]
        for person in response.json()
        if person["type"] == "User" and person["contributions"] >= MIN_COMMITS
    }


def is_maintainer(comment: dict, maintainers: set[str]) -> bool:
    """True when the comment comes from someone who works on the project."""
    return comment["author_association"] in PROJECT_ASSOCIATIONS or comment["author"] in maintainers


def _simplify(item: dict) -> dict:
    """Keep only the fields we need from the raw GitHub comment."""
    user = item["user"] or {}  # the account of a deleted user comes back as null
    return {
        "comment_id": item["id"],
        "author": user.get("login", "ghost"),
        # OWNER, MEMBER and COLLABORATOR mean the author works on the project, which is
        # how we tell a maintainer's answer from another user's reply.
        "author_association": item["author_association"],
        "is_bot": user.get("type") == "Bot",
        "body": (item["body"] or "").replace("\x00", ""),  # Postgres rejects NUL bytes
        "created_at": item["created_at"],
    }
