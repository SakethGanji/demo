"""Small helpers shared by the bots services: ids, slugs, and the full-text query both search paths use."""

from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy import Text, cast, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

ENGLISH = literal_column("'english'")
# Paths and file names are one token to the english parser; the index also holds them with these turned into spaces.
PUNCT, SPACES = "/._:-", "     "


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "item"


async def free_slug(session: AsyncSession, model: Any, project_id: str, name: str) -> str:
    """A slug for ``name`` that no row of ``model`` in the project has yet ("ui-tester", then "ui-tester-2")."""
    base = slugify(name)
    taken = set((await session.execute(select(model.slug).where(model.project_id == project_id, model.slug.like(f"{base}%")))).scalars().all())
    slug, n = base, 1
    while slug in taken:
        n += 1
        slug = f"{base}-{n}"
    return slug


def ts_query(q: str, *, any_word: bool = False) -> Any:
    """The tsquery for what a person typed: every word must match, as written or with its punctuation removed
    ("/cart" and "cart" find each other). ``any_word`` relaxes it to any of the words, for questions in a sentence."""
    query = func.websearch_to_tsquery(ENGLISH, q).op("||")(func.websearch_to_tsquery(ENGLISH, func.translate(q, PUNCT, SPACES)))
    if any_word:
        query = func.to_tsquery(ENGLISH, func.replace(cast(query, Text), "&", "|"))
    return query


def searchable(*columns: Any) -> Any:
    """A tsvector over text columns that have no stored one, built the same way as ``memory_entries.tsv``."""
    joined = columns[0]
    for c in columns[1:]:
        joined = joined.op("||")(" ").op("||")(c)
    return func.to_tsvector(ENGLISH, joined.op("||")(" ").op("||")(func.translate(joined, PUNCT, SPACES)))
