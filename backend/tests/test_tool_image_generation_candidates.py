"""Tests for tool image generation candidate selection."""

from __future__ import annotations

from pathlib import Path

from sqlmodel import Session

from app.features.tools.models.tool_type import ToolType
from app.features.media.application.image_kinds import select_tools as _select_candidates


def test_select_candidates_skips_existing_local_image(
    session: Session, tmp_path: Path, monkeypatch
):
    session.add(
        ToolType(
            name="Orbit Survey",
            category="prospecting",
            scientific_tool="satellite imagery",
            description="A",
            rarity=2,
        )
    )
    session.add(
        ToolType(
            name="Geo Hammer",
            category="excavation",
            scientific_tool="geological hammer",
            description="B",
            rarity=1,
        )
    )
    session.commit()

    (tmp_path / "Orbit Survey.png").write_bytes(b"x")
    existing_stems = {"orbit survey"}

    candidates, skipped_existing = _select_candidates(
        session,
        output_dir=tmp_path,
        existing_stems=existing_stems,
    )

    assert skipped_existing == 1
    assert len(candidates) == 1
    assert candidates[0].row.name == "Geo Hammer"
