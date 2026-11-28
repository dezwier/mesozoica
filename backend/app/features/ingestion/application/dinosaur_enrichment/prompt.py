"""Build OpenAI prompts for dinosaur enrichment."""

from __future__ import annotations

import json
import logging
import re

from bs4 import BeautifulSoup

logger = logging.getLogger("dinosaur_enrich")

# gpt-5-mini input cap is 272k tokens; keep ample headroom for the prompt wrapper.
_MAX_ARTICLE_CHARS = 100_000

_SYSTEM_INSTRUCTION = """You are a paleontology data assistant.
Read the Wikipedia article text and return ONLY valid JSON (no markdown, no explanations).
Use null for any field the article does not clearly state. Do not invent or estimate data."""

_USER_PREFIX = """Extract animal genus metadata from the article below.

Return a JSON object with exactly these keys:
{
  "length": "body length in metric units, or null",
  "mass": "body mass in metric units, or null",
  "location": "geographic region(s) where fossils were discovered, or null",
  "diet_type": "herbivore, carnivore, omnivore, piscivore, insectivore, filter-feeder, unknown, or null",
  "short_description": "one catchy but truthful sentence for a museum card, or null"
}

Formatting rules for length and mass:
- length: use cm or m only (e.g. "150 cm", "12 m", "5-10 m"). Convert from feet, inches, etc.
- mass: use kg or t only (e.g. "700 kg", "7 t", "5-10 t"). Convert from pounds, short tons, etc.
- Ranges are allowed when the article gives a range (e.g. "5-10 t", "8-12 m").
- Use null when the article does not clearly state a body length or mass. Do not guess.

Genus name: """


def _article_plain_text(article: str | None, *, max_chars: int = _MAX_ARTICLE_CHARS) -> str:
    """Strip Wikipedia HTML to plain text and cap length for the LLM context window."""
    raw = (article or "").strip()
    if not raw:
        return ""

    if "<" in raw and ">" in raw:
        soup = BeautifulSoup(raw, "html.parser")
        for tag in soup(["script", "style", "table", "sup", "ref"]):
            tag.decompose()
        text = soup.get_text("\n", strip=True)
    else:
        text = raw

    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) <= max_chars:
        return text
    logger.info(
        "dinosaur_enrich: truncated article for prompt from %d to %d chars",
        len(text),
        max_chars,
    )
    return text[: max_chars - 3].rstrip() + "..."


def build_enrichment_prompt(*, name: str, article: str | None) -> tuple[str, str]:
    """Return (system_instruction, user_prompt) for OpenAI enrich."""
    payload = {
        "name": name,
        "article_text": _article_plain_text(article),
    }
    user_prompt = (
        _USER_PREFIX
        + name
        + "\n\n---\n\nArticle text:\n\n"
        + json.dumps(payload, ensure_ascii=False)
    )
    return _SYSTEM_INSTRUCTION, user_prompt
