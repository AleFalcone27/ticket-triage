"""Clean documentation pages and split them into chunks small enough to embed."""

import re

from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

# Sizes are in characters. ~1000 characters is about 250 tokens, well under the
# embedding model's 512-token limit, and large enough to keep a short code block whole.
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 100  # neighbouring chunks share a little text so no sentence is cut off cold

# Splits at markdown headings first, then code fences, then paragraphs, then lines,
# so chunks follow the structure of the page instead of cutting at a fixed position.
_splitter = RecursiveCharacterTextSplitter.from_language(
    Language.MARKDOWN, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
)

# The docs mix two languages with blocks like ":::python ... :::" and ":::js ... :::".
# Tickets are about the Python library, so JavaScript blocks are dropped entirely.
# Markers are sometimes indented, when they sit inside a tab or a step.
_JS_BLOCK = re.compile(r"^[ \t]*:::js[ \t]*\n.*?^[ \t]*:::[ \t]*$\n?", re.MULTILINE | re.DOTALL)
# What is left of the Python blocks: the ":::python" opener and the ":::" closer.
_BLOCK_MARKER = re.compile(r"^[ \t]*:::(python)?[ \t]*$\n?", re.MULTILINE)
# A line holding only a component tag, such as <Tab title="Python"> or </Note>.
_TAG_ONLY_LINE = re.compile(r"^\s*</?[A-Z]\w*[^>]*>\s*$")
# A line importing a shared snippet, such as: import Foo from '/snippets/foo.mdx'
_SNIPPET_IMPORT = re.compile(r"^import\s+.*from\s+['\"]/snippets/")


def clean_mdx(text: str) -> str:
    """Remove MDX-only syntax that is noise for retrieval; keep the prose and the code."""
    # Frontmatter (the block between the first two --- lines) is metadata, not content.
    if text.startswith("---"):
        text = text.split("---", 2)[2]
    # MDX comments: {/* ... */}
    text = re.sub(r"\{/\*.*?\*/\}", "", text, flags=re.DOTALL)
    # Keep Python only: remove the JavaScript blocks, then the leftover block markers.
    text = _JS_BLOCK.sub("", text)
    text = _BLOCK_MARKER.sub("", text)

    kept = []
    in_code = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code  # entering or leaving a code block
        # Inside code blocks every line is real content, e.g. Python's `import os`.
        if not in_code and (_TAG_ONLY_LINE.match(line) or _SNIPPET_IMPORT.match(line)):
            continue
        if not in_code and line.startswith("<a id="):  # anchor stubs for old deep links
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def chunk_page(text: str) -> list[str]:
    """Clean one documentation page and return its chunks, in reading order."""
    return _splitter.split_text(clean_mdx(text))


def chunk_issue(title: str, body: str) -> list[str]:
    """Return the chunks of one issue. GitHub issue templates hold hidden <!-- hints -->; drop them."""
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL).strip()
    # An issue with no description is still findable by its title.
    return _splitter.split_text(body) if body else [title]
