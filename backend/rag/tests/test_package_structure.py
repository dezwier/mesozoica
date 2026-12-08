"""Keep package root as __init__ only; everything else lives in clean subpackages."""

import ast
import importlib
from pathlib import Path

PACKAGE = Path(__file__).parents[1] / "src" / "mesozoica_ai"
PACKAGES = {"common", "index", "generate"}


def test_root_contains_only_init_and_typed_marker():
    directories = {
        path.name
        for path in PACKAGE.iterdir()
        if path.is_dir() and not path.name.startswith("__")
    }
    assert directories == PACKAGES
    assert {path.name for path in PACKAGE.glob("*") if path.is_file()} == {
        "__init__.py",
        "py.typed",
    }


def test_root_public_surface_is_pipeline_callables():
    root = importlib.import_module("mesozoica_ai")
    assert set(root.__all__) == {
        "AiConfig",
        "chunk_documents",
        "embed_chunks",
        "embed_query",
        "ensure_index",
        "index_chunks",
        "prompt_rag",
        "retrieve_chunks",
        "sync_documents",
    }


def test_feature_packages_only_depend_on_allowed_peers():
    """index→common; generate→common+index."""
    allowed = {
        "index": {"mesozoica_ai.common"},
        "generate": {"mesozoica_ai.common", "mesozoica_ai.index"},
    }
    for owner, allowed_for in allowed.items():
        for path in (PACKAGE / owner).rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            imported: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module)
            peer_hits = [
                name
                for name in imported
                if name.startswith("mesozoica_ai.")
                and name != f"mesozoica_ai.{owner}"
                and not name.startswith(f"mesozoica_ai.{owner}.")
                and not any(
                    name == allowed or name.startswith(allowed + ".")
                    for allowed in allowed_for
                )
                and name != "mesozoica_ai"
            ]
            assert not peer_hits, f"{path} imports peers {peer_hits}"


def test_domain_packages_export_expected_helpers():
    common = importlib.import_module("mesozoica_ai.common")
    assert {"AiConfig", "Document", "SqlModelKnowledgeRepository"} <= set(common.__all__)
    index = importlib.import_module("mesozoica_ai.index")
    assert {"embed_query", "retrieve_chunks"} <= set(index.__all__)
    generate = importlib.import_module("mesozoica_ai.generate")
    assert set(generate.__all__) == {
        "answer_from_index",
        "answer_question",
        "prompt_rag",
        "retrieved_chunk_record",
        "GroundedAnswer",
    }
