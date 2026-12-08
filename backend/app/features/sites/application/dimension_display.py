"""Accuracy-aware blurry bands for site odd_* axes (card display)."""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from enum import IntEnum

from app.features.game_config.public import get_game_config
from app.features.progression.public import resolve_scalar_main_param

# Keep in sync with Flutter site_dimension_display.dart
_MAX_RANGE_WIDTH = 1.0
_MAX_CENTER_JITTER = 0.45
_MAX_BLUR_SIGMA = 16.0
_DEPTH_PRECISE_EPSILON = 1e-9
class SiteDimensionKey(IntEnum):
    DINO = 0
    FOSSIL = 1
    COMPLETENESS = 2
    QUALITY = 3
    DEPTH = 4


@dataclass(frozen=True)
class SiteDimensionBand:
    range_start: float
    range_end: float
    blur_sigma: float
    effective_accuracy: float


_ACCURACY_PARAM = "document_accuracy"


def apply_dimension_accuracy_noise(
    baseline_accuracy: float,
    *,
    site_id: int,
    dimension: SiteDimensionKey,
) -> float:
    """Stable per-site / per-axis jitter around the skill baseline accuracy.

    Applied after level (and before tools / exploration boost). Same seed →
    same offset for a given site axis. Amplitude from
    ``site_stewardship.accuracy_noise`` (YAML). Keep in sync with Flutter
    ``applyDimensionAccuracyNoise``.
    """
    base = min(1.0, max(0.0, float(baseline_accuracy)))
    noise = get_game_config().site_stewardship.accuracy_noise
    seed_material = f"{int(site_id)}:{int(dimension)}:acc".encode()
    digest = hashlib.md5(seed_material).digest()
    # [0, 1) from first 4 bytes — must match Flutter Endian.big Uint32 / 2^32.
    unit = int.from_bytes(digest[:4], "big") / 0x100000000
    amplitude = float(noise.max_delta)
    jitter = (unit * 2.0 - 1.0) * amplitude
    return min(1.0, max(0.0, base + jitter))


def apply_documentation_progress(
    skill_accuracy: float,
    documentation_progress: float,
) -> float:
    """Add time-based documentation progress to skill accuracy, capped at 1."""
    boost = min(1.0, max(0.0, float(documentation_progress)))
    return min(1.0, max(0.0, float(skill_accuracy) + boost))


def site_is_fully_documented(
    *,
    site_id: int,
    odd_dino_count: float | None,
    odd_fossil_count: float | None,
    odd_completeness: float | None,
    odd_quality: float | None,
    odd_depth: float | None,
    skill_level: int,
    documentation_progress: float,
) -> bool:
    """True when all five display accuracies are at 100%."""
    bands = build_site_dimension_bands(
        site_id=site_id,
        odd_dino_count=odd_dino_count,
        odd_fossil_count=odd_fossil_count,
        odd_completeness=odd_completeness,
        odd_quality=odd_quality,
        odd_depth=odd_depth,
        skill_level=skill_level,
        documentation_progress=documentation_progress,
    )
    present = [band for band in bands.values() if band is not None]
    if len(present) < len(SiteDimensionKey):
        return False
    return all(band.effective_accuracy >= 1.0 - 1e-9 for band in present)


def resolve_site_stewardship_accuracies(*, skill_level: int = 1) -> dict[str, float]:
    """Effective documentation accuracy: base → level modifiers.

    Single skill baseline; cards apply per-axis ``accuracy_noise`` separately.
    """
    cfg = get_game_config().site_stewardship
    value = resolve_scalar_main_param(
        base=float(cfg.main_params.document_accuracy),
        level_entries=list(cfg.level_modifiers.get(_ACCURACY_PARAM, [])),
        skill_level=skill_level,
        clamp_unit=True,
    )
    return {_ACCURACY_PARAM: value}


def resolve_site_dimension_band(
    *,
    dimension: SiteDimensionKey,
    true_value: float,
    accuracy: float,
    site_id: int,
) -> SiteDimensionBand:
    """Stable, accuracy-aware blurry range for one site dimension axis."""
    clamped_true = min(1.0, max(0.0, float(true_value)))
    is_depth_surface = (
        dimension == SiteDimensionKey.DEPTH
        and clamped_true <= _DEPTH_PRECISE_EPSILON
    )
    effective_accuracy = 1.0 if is_depth_surface else min(1.0, max(0.0, float(accuracy)))
    uncertainty = 1.0 - effective_accuracy

    if uncertainty <= 0:
        return SiteDimensionBand(
            range_start=clamped_true,
            range_end=clamped_true,
            blur_sigma=0.0,
            effective_accuracy=effective_accuracy,
        )

    seed_material = f"{int(site_id)}:{int(dimension)}".encode()
    seed = int(hashlib.md5(seed_material).hexdigest()[:8], 16)
    rng = random.Random(seed)

    center_jitter = (rng.random() * 2.0 - 1.0) * uncertainty * _MAX_CENTER_JITTER
    center = min(1.0, max(0.0, clamped_true + center_jitter))

    total_width = uncertainty * _MAX_RANGE_WIDTH
    left_frac = 0.2 + rng.random() * 0.6  # [0.2, 0.8]
    start = center - total_width * left_frac
    end = center + total_width * (1.0 - left_frac)

    if start < 0:
        end = min(1.0, max(0.0, end - start))
        start = 0.0
    if end > 1:
        start = min(1.0, max(0.0, start - (end - 1.0)))
        end = 1.0

    return SiteDimensionBand(
        range_start=start,
        range_end=end,
        blur_sigma=uncertainty * _MAX_BLUR_SIGMA,
        effective_accuracy=effective_accuracy,
    )


def build_site_dimension_bands(
    *,
    site_id: int,
    odd_dino_count: float | None,
    odd_fossil_count: float | None,
    odd_completeness: float | None,
    odd_quality: float | None,
    odd_depth: float | None,
    skill_level: int = 1,
    documentation_progress: float = 0.0,
) -> dict[SiteDimensionKey, SiteDimensionBand | None]:
    accuracies = resolve_site_stewardship_accuracies(skill_level=skill_level)
    values = {
        SiteDimensionKey.DINO: odd_dino_count,
        SiteDimensionKey.FOSSIL: odd_fossil_count,
        SiteDimensionKey.COMPLETENESS: odd_completeness,
        SiteDimensionKey.QUALITY: odd_quality,
        SiteDimensionKey.DEPTH: odd_depth,
    }
    out: dict[SiteDimensionKey, SiteDimensionBand | None] = {}
    for key, true_value in values.items():
        if true_value is None:
            out[key] = None
            continue
        accuracy_key = _ACCURACY_PARAM
        skill_acc = accuracies.get(accuracy_key, 0.0)
        noisy_acc = apply_dimension_accuracy_noise(
            skill_acc, site_id=site_id, dimension=key
        )
        out[key] = resolve_site_dimension_band(
            dimension=key,
            true_value=float(true_value),
            accuracy=apply_documentation_progress(
                noisy_acc, documentation_progress
            ),
            site_id=site_id,
        )
    return out
