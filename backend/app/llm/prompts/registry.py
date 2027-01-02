"""Owner: P2 - Versioned prompt registry with SHA-256 content hashing.

WHY THIS FILE EXISTS (Study Note):
In scientific evaluation and enterprise compliance, saying "we used a prompt"
is not reproducible. Every prompt file lives under prompts/<version>/<name>.md
and gets a SHA-256 hash when loaded. Recording (version, content_hash) on every
solver run lets faculty and evaluators verify *exactly* which wording ran
before vs after a rewrite.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

PROMPTS_ROOT = Path(__file__).resolve().parent
_LEADING_COMMENT_RE = re.compile(r"\A<!--.*?-->\s*", re.DOTALL)


@dataclass(frozen=True)
class LoadedPrompt:
    """Loaded prompt template together with immutable version metadata."""

    name: str
    version: str
    content_hash: str
    template: str

    @property
    def version_tag(self) -> str:
        """Short tag logged in telemetry and solver runs, e.g. 'v1#a1b2c3d4'."""
        return f"{self.version}#{self.content_hash[:8]}"

    def render(self, **variables: object) -> str:
        """Substitute {{key}} placeholders without Python .format() brace traps.

        Using {{key}} avoids crashes when question text or JSON schemas contain
        literal curly braces like `{}` or `{"a": 1}`.
        """
        rendered = self.template
        for key, value in variables.items():
            rendered = rendered.replace("{{" + key + "}}", str(value))
        return rendered


def load_prompt(name: str, version: str = "v1") -> LoadedPrompt:
    """Load prompts/<version>/<name>.md and compute its SHA-256 hash."""
    clean_name = name.removesuffix(".md").strip()
    path = PROMPTS_ROOT / version / f"{clean_name}.md"
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path}")
    raw_text = path.read_text(encoding="utf-8").strip()
    digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
    # Strip internal owner/version HTML comment so it doesn't waste tokens or leak metadata to LLMs.
    clean_text = _LEADING_COMMENT_RE.sub("", raw_text).strip()
    return LoadedPrompt(
        name=clean_name,
        version=version,
        content_hash=digest,
        template=clean_text,
    )
