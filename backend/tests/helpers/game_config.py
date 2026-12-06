"""Load the bundled game config YAML in tests."""

from pathlib import Path

from app.features.game_config.domain import GameConfig, build_game_config, load_yaml_documents


def load_game_config(config_dir: Path | None = None) -> GameConfig:
    return build_game_config(load_yaml_documents(config_dir))
