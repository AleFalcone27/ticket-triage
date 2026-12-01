"""Download documentation pages (markdown files) from a folder of a GitHub repository."""

from collections.abc import Iterator

import httpx

from app.github_issues import API_URL, github_headers, raise_for_status

RAW_URL = "https://raw.githubusercontent.com"
PAGE_SUFFIXES = (".md", ".mdx")


def fetch_docs(
    repo: str, branch: str, folder: str, site_url: str, token: str | None = None
) -> Iterator[dict]:
    """Yield every markdown page found under `folder` of `repo`."""
    with httpx.Client(headers=github_headers(token), timeout=30) as client:
        # One API call lists every file in the folder, including its subfolders.
        response = client.get(
            f"{API_URL}/repos/{repo}/git/trees/{branch}:{folder}", params={"recursive": 1}
        )
        raise_for_status(response)
        tree = response.json()
        if tree["truncated"]:  # GitHub cuts huge trees; our folder is small, so this is a bug
            raise RuntimeError(f"File list for {folder} was truncated by GitHub")

        for entry in tree["tree"]:
            if entry["type"] != "blob" or not entry["path"].endswith(PAGE_SUFFIXES):
                continue

            # File contents come from raw.githubusercontent.com, which does not count
            # against the API rate limit.
            raw = client.get(f"{RAW_URL}/{repo}/{branch}/{folder}/{entry['path']}")
            raw.raise_for_status()

            yield {
                "path": entry["path"],
                "title": _title(raw.text, entry["path"]),
                "content": raw.text,
                "sha": entry["sha"],  # changes whenever the file changes
                "url": _page_url(site_url, entry["path"]),
            }


def _title(text: str, path: str) -> str:
    """Read `title:` from the frontmatter block at the top of the file (between --- lines)."""
    if text.startswith("---"):
        for line in text.split("---", 2)[1].splitlines():
            if line.startswith("title:"):
                return line.removeprefix("title:").strip().strip("\"'")
    return path  # no title found: fall back to the file path


def _page_url(site_url: str, path: str) -> str:
    """Link to the published page: persistence.mdx -> <site>/persistence."""
    return f"{site_url}/{path.rsplit('.', 1)[0]}"
