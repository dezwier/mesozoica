# Mesozoica AI

`mesozoica_ai` is the retrieval half of Mesozoica's RAG: embed a question, retrieve
chunks from Azure AI Search, and generate a cited structured answer. The field
assistant (`app/features/assistant`) is its only caller.

## Layout

```text
mesozoica_ai/
  __init__.py     pipeline verbs only
  common/         AiConfig, Document, errors, tokens, the knowledge-table reader
  index/          chunk / embed / sync / retrieve (Azure AI Search)
  generate/       prompt_rag, answer_from_index, answer_question
```

## Quick import

```python
from mesozoica_ai.common import AiConfig
from mesozoica_ai.index import embed_query, retrieve_chunks
from mesozoica_ai.generate import answer_from_index
```

## Tests

```bash
cd backend
.venv/bin/python -m pytest rag/tests -q
```

The index and the `dinosaur_knowledge_source` / `_doc` / `_chunk` tables were filled
by an offline acquire/embed/ingest pipeline that has since been removed; the app only
reads them.
