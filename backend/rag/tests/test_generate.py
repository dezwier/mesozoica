from types import SimpleNamespace

import pytest
from langchain_core.runnables import RunnableLambda
from mesozoica_ai.common.config import AiConfig as RagConfig
from mesozoica_ai.common.errors import CitationError
from mesozoica_ai.common.models import CitedOutput, Evidence
from mesozoica_ai.common.tokens import TokenCounter
from mesozoica_ai.generate import prompt as rag_prompt
from mesozoica_ai.generate import prompt_rag
from mesozoica_ai.generate.prompt import _coerce_citations, _pack_evidence
from pydantic import BaseModel


class CharacterEncoding:
    name = "characters"
    def encode(self, text, *, disallowed_special=()): return [ord(x) for x in text]
    def decode(self, tokens): return "".join(chr(x) for x in tokens)


COUNTER = TokenCounter("characters", encoding=CharacterEncoding())


def _chunk(identifier, document_id, text="Evidence"):
    return Evidence(
        id=identifier,
        document_id=document_id,
        text=text,
        source="test",
        url="https://example.test",
    )


def test_prompt_budget():
    evidence, included, omitted = _pack_evidence(
        [_chunk("one", "doc-1", "word " * 100), _chunk("two", "doc-2")],
        token_budget=180, token_counter=COUNTER,
    )
    assert "one" in evidence and included == ["one"] and omitted == ["two"]


def test_coerce_citations_drops_unknown_ids_when_valid_remain():
    class Answer(CitedOutput):
        answer: str

    parsed = Answer(answer="ok", source_chunk_ids=["one", "missing"])
    coerced = _coerce_citations(parsed, ["one", "two"])
    assert coerced.source_chunk_ids == ["one"]
    replaced = _coerce_citations(
        Answer(answer="bad", source_chunk_ids=["missing"]),
        ["one", "two"],
    )
    assert replaced.source_chunk_ids == ["one", "two"]
    with pytest.raises(CitationError, match="at least one"):
        _coerce_citations(Answer(answer="empty", source_chunk_ids=["missing"]), [])


class Quiz(CitedOutput):
    question: str


class UncitedQuiz(BaseModel):
    question: str
    source_chunk_ids: list[str]


class FakeChat:
    def __init__(self, output):
        self.output = output
        self.kwargs = None
    def with_structured_output(self, output_model, **kwargs):
        self.kwargs = kwargs
        return RunnableLambda(lambda prompt: {
            "parsed": self.output, "raw": SimpleNamespace(usage_metadata={"input_tokens": 10}),
            "parsing_error": None,
        })


def _rag_config():
    return RagConfig(
        _env_file=None,
        openai_endpoint="https://openai.test",
        openai_api_key="secret",
        embedding_deployment="embedding",
        search_endpoint="https://search.test",
        search_query_key="query",
        search_index="knowledge",
        chat_deployment="chat",
        max_prompt_tokens=3000,
        max_completion_tokens=100,
        prompt_safety_margin=50,
    )


def test_prompt_rag_uses_strict_schema_and_returns_model_directly(monkeypatch):
    chat = FakeChat(Quiz(question="Question?", source_chunk_ids=["one"]))
    monkeypatch.setattr(rag_prompt, "ChatOpenAI", lambda **kwargs: chat)
    monkeypatch.setattr(rag_prompt, "TokenCounter", lambda encoding: COUNTER)
    result = prompt_rag(
        Quiz,
        query="Make a question",
        evidence=[_chunk("one", "doc-1")],
        trace_config={"tags": ["test"]},
        config=_rag_config(),
    )
    assert result.question == "Question?"
    assert chat.kwargs["strict"] is True


def test_prompt_rag_drops_unknown_citations(monkeypatch):
    chat = FakeChat(Quiz(question="Question?", source_chunk_ids=["one", "hallucinated"]))
    monkeypatch.setattr(rag_prompt, "ChatOpenAI", lambda **kwargs: chat)
    monkeypatch.setattr(rag_prompt, "TokenCounter", lambda encoding: COUNTER)
    result = prompt_rag(
        Quiz,
        query="Make a question",
        evidence=[_chunk("one", "doc-1")],
        config=_rag_config(),
    )
    assert result.source_chunk_ids == ["one"]


def test_magic_citation_field_is_not_validated_without_explicit_base_model(monkeypatch):
    output = UncitedQuiz(question="Question?", source_chunk_ids=["not-real"])
    monkeypatch.setattr(rag_prompt, "ChatOpenAI", lambda **kwargs: FakeChat(output))
    monkeypatch.setattr(rag_prompt, "TokenCounter", lambda encoding: COUNTER)
    result = prompt_rag(
        UncitedQuiz, query="Question", evidence=[_chunk("one", "doc-1")],
        config=_rag_config(),
    )
    assert result.source_chunk_ids == ["not-real"]


def test_answer_question_uses_evidence_only_without_application_context(monkeypatch):
    from mesozoica_ai.generate import GroundedAnswer, answer_question
    from mesozoica_ai.generate import answer as answer_mod

    captured: dict = {}

    def fake_answer_from_index(output_model, *, query, filters, config, application_context, instructions, mode=None):
        captured.update(
            {
                "output_model": output_model,
                "query": query,
                "filters": filters,
                "application_context": application_context,
                "instructions": instructions,
                "mode": mode,
            }
        )
        return GroundedAnswer(
            answer="Abrosaurus was a sauropod.",
            source_chunk_ids=["ev-1"],
        )

    monkeypatch.setattr(answer_mod, "answer_from_index", fake_answer_from_index)
    result = answer_question(
        query="What was Abrosaurus?",
        subject_id=12,
        config=_rag_config(),
        mode="hybrid",
    )
    assert result.answer.startswith("Abrosaurus")
    assert captured["output_model"] is GroundedAnswer
    assert captured["application_context"] is None
    assert captured["filters"] == {
        "namespace": "mesozoica",
        "subject_id": "dinosaur:12",
    }
    assert captured["mode"] == "hybrid"
    assert "only the supplied evidence" in captured["instructions"]


def test_retrieved_chunk_record_exposes_ranking_and_provenance():
    from mesozoica_ai.common.models import RetrievedChunk, SourceMetadata
    from mesozoica_ai.generate import retrieved_chunk_record

    record = retrieved_chunk_record(
        RetrievedChunk(
            id="chunk-1",
            document_id="doc-1",
            text="Abrosaurus was a sauropod.",
            metadata=SourceMetadata(
                source="openalex",
                source_id="W123",
                title="Paper title",
                section="Abstract",
                section_path=["Abstract"],
                source_url="https://example.test/paper",
                namespace="mesozoica",
                subject_id="dinosaur:12",
                subject_name="Abrosaurus",
            ),
            chunk_index=0,
            score=12.5,
            reranker_score=2.1,
        )
    )
    assert record == {
        "id": "chunk-1",
        "document_id": "doc-1",
        "chunk_index": 0,
        "score": 12.5,
        "reranker_score": 2.1,
        "source": "openalex",
        "source_id": "W123",
        "title": "Paper title",
        "section": "Abstract",
        "section_path": ["Abstract"],
        "source_url": "https://example.test/paper",
        "namespace": "mesozoica",
        "subject_id": "dinosaur:12",
        "subject_name": "Abrosaurus",
        "published_at": None,
        "text": "Abrosaurus was a sauropod.",
    }
