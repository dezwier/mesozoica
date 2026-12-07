"""Persistence metadata registration remains explicit and fingerprinted."""

import hashlib
import json

from sqlmodel import SQLModel

import app.model_registry  # noqa: F401

EXPECTED_TABLES = {
    "lfd_jobs",
    "lfd_cron_settings",
    "lfd_config",
    "lfd_config_history",
    "dinosaur",
    "dinosaur_type",
    "lfd_llm_usage",
    "fossil",
    "game_config_release",
    "game_config_revision",
    "dinosaur_knowledge_chunk",
    "dinosaur_knowledge_doc",
    "dinosaur_knowledge_source",
    "site",
    "site_type",
    "tool",
    "tool_session",
    "tool_session_event",
    "tool_type",
    "user",
    "user_device_token",
    "user_dinosaur",
    "user_fossil",
    "user_notification",
    "user_site",
    "user_tool",
    "user_user",
    "weather",
}


def test_feature_model_registry_registers_existing_tables() -> None:
    assert set(SQLModel.metadata.tables) == EXPECTED_TABLES


def test_sqlmodel_table_and_column_metadata_fingerprint() -> None:
    payload = []
    for name, table in sorted(SQLModel.metadata.tables.items()):
        columns = [
            (column.name, str(column.type), column.nullable, column.primary_key, column.unique)
            for column in table.columns
        ]
        payload.append((name, columns))
    fingerprint = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()
    ).hexdigest()
    assert fingerprint == "c23e2c0f88d55a22cfb5cf09dd24f3d27078980274869ae23bbc2ba4de6e387b"
