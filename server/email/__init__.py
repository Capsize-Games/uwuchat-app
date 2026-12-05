"""Email ingest — Fastmail/JMAP integration for UwUchat.

The JMAP client itself (``EmailProvider``/``FastmailJMAPProvider``),
concurrent body fetching, and quote-stripping/automated-classification
preprocessing live in the standalone ``capsize-fastmail`` package
(https://github.com/Capsize-Games/capsize-fastmail) — extracted for
reuse across Capsize projects (plan phase 2 follow-up, 2026-09-18).
Everything below is UwUchat-specific: DB persistence, RAG indexing,
contact/co-occurrence graphs, and Celery orchestration.

Subpackages:
  routes.py         — Account linking / unlinking API (Phase 0)
  _route_helpers.py — Cascade-delete helper
  sync_engine.py    — Signal handler; enqueues the Celery sync task
  sync_delta.py     — JMAP Email/changes delta sync (Phase 1)
  sync_pipeline.py  — Phases 2–4 processing after metadata persist
  sync_progress_events.py — emit_progress/emit_complete entry points
  sync_progress_store.py  — Redis-backed cross-process progress store
  contacts.py       — Contact extraction + response-time heuristics (Phase 2)
  summarizer.py     — Level-1 LLM thread summarization (Phase 3)
  extractor.py      — Level-2 LLM fact extraction (Phase 4)
"""
