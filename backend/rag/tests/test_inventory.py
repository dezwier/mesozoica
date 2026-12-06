from mesozoica_ai.common.inventory import (
    KnowledgeOverview,
    StoreCounts,
    azure_knowledge_overview_from_rows,
    azure_store_counts_from_rows,
)


def test_azure_knowledge_overview_from_rows():
    overview = azure_knowledge_overview_from_rows(
        [
            {"id": "1", "subject_id": "dinosaur:1", "source": "wikipedia", "source_id": "wiki-1"},
            {"id": "2", "subject_id": "dinosaur:1", "source": "wikipedia", "source_id": "wiki-1"},
            {"id": "3", "subject_id": "dinosaur:1", "source": "openalex", "source_id": "W1"},
            {"id": "4", "subject_id": "dinosaur:1", "source": "openalex", "source_id": "W1"},
            {"id": "5", "subject_id": "dinosaur:2", "source": "openalex", "source_id": "W2"},
        ]
    )
    assert overview == KnowledgeOverview(
        dinosaurs=2,
        wikipedia_dinos=1,
        wikipedia_units=2,
        openalex_dinos=2,
        openalex_papers=2,
        openalex_units=3,
        unit_label="chunks",
    )
    # Per-source log helper used by acquire/embed/ingest scripts.
    class _Capture:
        def __init__(self) -> None:
            self.messages: list[str] = []

        def info(self, msg: str, *args) -> None:
            self.messages.append(msg % args if args else msg)

    capture = _Capture()
    overview.log(capture, prefix="inventory Azure")
    assert capture.messages[0] == "inventory Azure: 2 dino(s)"
    assert "wikipedia: 1 dino(s) / 2 chunks" in capture.messages[1]
    assert "openalex: 2 dino(s) / 2 paper(s) / 3 chunks" in capture.messages[2]


def test_azure_store_counts_from_rows():
    counts = azure_store_counts_from_rows(
        [
            {
                "id": "1",
                "subject_id": "dinosaur:1",
                "source": "wikipedia",
                "source_id": "wiki-1",
                "document_id": "doc-a",
            },
            {
                "id": "2",
                "subject_id": "dinosaur:1",
                "source": "wikipedia",
                "source_id": "wiki-1",
                "document_id": "doc-a",
            },
            {
                "id": "3",
                "subject_id": "dinosaur:1",
                "source": "openalex",
                "source_id": "W1",
                "document_id": "doc-b",
            },
            {
                "id": "4",
                "subject_id": "dinosaur:2",
                "source": "openalex",
                "source_id": "W2",
                "document_id": "doc-c",
            },
        ]
    )
    assert counts == StoreCounts(dinosaurs=2, sources=3, docs=3, chunks=4)
    assert "2 unique dino(s)" in counts.summary_line()
    assert "3 source-row(s)" in counts.summary_line()
