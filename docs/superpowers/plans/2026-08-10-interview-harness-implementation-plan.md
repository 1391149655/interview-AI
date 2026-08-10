# Interview Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将现有 LangChain classic 单体面试 Agent 改造为可恢复、可观测、可评估的简历证据驱动 Interview Harness。

**Architecture:** 保留 FastAPI、Redis、Qdrant 和现有前端作为迁移基础；新增 domain/application/runtime 分层，用 LangGraph 表达面试状态图，用 PostgreSQL 保存业务状态和运行记录，用 Harness 统一控制上下文、工具、预算、超时、重试和报告。MCP 暂不进入核心流程，只在后续作为外部适配器。

**Tech Stack:** Python 3.10+, FastAPI, LangGraph/LangChain 1.x, Pydantic v2, PostgreSQL, Redis, Qdrant, pytest, OpenTelemetry, Docker Compose。

---

## Scope and sequencing

工作拆成三个可独立验收的子项目：

1. **Runtime Core**：状态模型、工作流、Harness 策略和报告结构；先用 fake model/tool 完成测试。
2. **Evidence and Persistence**：简历抽取、结构化数据、RAG rubric、证据缺口报告。
3. **Productionization**：API 迁移、流式事件、可靠性、可观测性、评估和部署。

每个子项目完成后都能运行一条端到端路径，不在第一步重写整个 `server.py`。

### Task 1: 建立可重复的测试和依赖基线

**Files:**
- Create: `pyproject.toml`
- Create: `tests/conftest.py`
- Create: `tests/test_imports.py`
- Modify: `requirements.txt`
- Create: `.env.example`

- [ ] **Step 1: Write the failing import test**

```python
def test_runtime_dependencies_importable():
    import fastapi
    import langgraph
    import pydantic
```

- [ ] **Step 2: Run the baseline test**

Run: `python -m pytest tests/test_imports.py -q`

Expected: the test either passes with the existing environment or reports the exact missing package; do not hide import failures.

- [ ] **Step 3: Pin the supported dependency family**

Move runtime dependencies to `pyproject.toml`, add `langgraph`, `langgraph-checkpoint-postgres`, `sqlalchemy`, `alembic`, `pydantic>=2`, `pytest`, `pytest-asyncio`, `opentelemetry-api`, and `opentelemetry-sdk`. Keep the old `requirements.txt` only as a generated compatibility list after the environment is validated. Do not add `langchain-classic` to new runtime modules.

- [ ] **Step 4: Add safe configuration defaults**

Create `.env.example` containing names only: `LLM_API_KEY`, `LLM_API_BASE`, `LLM_MODEL`, `DATABASE_URL`, `REDIS_URL`, `QDRANT_PATH`, and `RESUME_RETENTION_DAYS=7`. Never copy the existing `.env` into documentation or commit it.

- [ ] **Step 5: Run the import and syntax checks**

Run: `python -m pytest tests/test_imports.py -q` and `python -m compileall app tests`

Expected: PASS with no secret values printed.

## Task 2: Add domain models and deterministic run policy

**Files:**
- Create: `app/__init__.py`
- Create: `app/domain/__init__.py`
- Create: `app/domain/models.py`
- Create: `app/runtime/policy.py`
- Create: `tests/domain/test_models.py`
- Create: `tests/runtime/test_policy.py`

- [ ] **Step 1: Write model tests**

```python
def test_run_policy_rejects_excessive_limits():
    import pytest
    from app.runtime.policy import RunPolicy

    with pytest.raises(ValueError):
        RunPolicy(max_followups_per_gap=9)


def test_interview_state_is_json_serializable():
    from app.domain.models import InterviewState

    state = InterviewState.new("session-1", "resume-1")
    assert state.session_id == "session-1"
    assert state.status == "running"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/domain/test_models.py tests/runtime/test_policy.py -q`

Expected: FAIL because the new modules do not exist.

- [ ] **Step 3: Implement Pydantic models**

Define `InterviewState`, `ExperienceItem`, `AnswerEvaluation`, `GapItem`, `InterviewEvent`, and `RunPolicy`. Use Literal values for stage/status, bounded integers for steps and follow-ups, and a `model_dump(mode="json")` helper for checkpoint serialization.

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/domain/test_models.py tests/runtime/test_policy.py -q`

Expected: PASS.

## Task 3: Implement the Harness context and tool boundaries

**Files:**
- Create: `app/runtime/context.py`
- Create: `app/runtime/tool_gateway.py`
- Create: `app/runtime/errors.py`
- Create: `app/tools/contracts.py`
- Create: `tests/runtime/test_context.py`
- Create: `tests/runtime/test_tool_gateway.py`

- [ ] **Step 1: Write context tests**

```python
def test_evaluation_context_contains_only_relevant_material():
    from app.runtime.context import ContextBuilder

    context = ContextBuilder().for_evaluation(
        answer="我使用 Redis 做了缓存",
        rubric=["说明缓存击穿处理"],
        history=[{"content": "无关的自我介绍"}],
    )
    assert "缓存击穿" in context
    assert "无关的自我介绍" not in context
```

- [ ] **Step 2: Write tool gateway tests**

Cover schema validation, timeout classification, transient retry, permanent error no-retry, max result length, and idempotency-key propagation.

- [ ] **Step 3: Run tests to verify failure**

Run: `python -m pytest tests/runtime -q`

Expected: FAIL because the Harness modules do not exist.

- [ ] **Step 4: Implement the minimal boundaries**

`ContextBuilder` must provide `for_question`, `for_evaluation`, and `for_report`. `ToolGateway` must accept a typed tool contract and return a `ToolResult` with `status`, `value`, `error_type`, `attempts`, and `duration_ms`. It must never expose raw exception text to the model without classification.

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/runtime -q`

Expected: PASS.

## Task 4: Build the explicit LangGraph interview workflow

**Files:**
- Create: `app/graph/__init__.py`
- Create: `app/graph/state.py`
- Create: `app/graph/nodes.py`
- Create: `app/graph/routing.py`
- Create: `app/graph/workflow.py`
- Create: `tests/graph/test_workflow.py`

- [ ] **Step 1: Write graph transition tests**

```python
def test_core_gap_routes_to_followup():
    from app.graph.routing import next_after_evaluation

    assert next_after_evaluation({"evaluation": {"is_core_gap": True}}) == "followup"


def test_non_core_gap_routes_to_next_step():
    from app.graph.routing import next_after_evaluation

    assert next_after_evaluation({"evaluation": {"is_core_gap": False}}) == "next_step"
```

- [ ] **Step 2: Add fake model and fake tools to the tests**

The fake model returns deterministic structured JSON for experience extraction, question generation, evaluation, and report generation. Tests must not require an API key.

- [ ] **Step 3: Run tests to verify failure**

Run: `python -m pytest tests/graph/test_workflow.py -q`

Expected: FAIL because the graph modules do not exist.

- [ ] **Step 4: Implement the graph**

Add nodes for `extract_resume`, `classify_experience`, `ask_question`, `wait_for_answer`, `evaluate_answer`, `decide_followup`, `record_gap`, and `build_report`. The graph must pause with a `waiting_user` status between question and answer. Use `thread_id=session_id` for checkpoint lookup.

- [ ] **Step 5: Add retry and step policy at graph boundaries**

Apply the `RunPolicy` max-step and max-follow-up checks in routing. A budget breach routes to `build_report` with a `budget_exhausted` event instead of raising an unhandled exception.

- [ ] **Step 6: Run graph tests**

Run: `python -m pytest tests/graph/test_workflow.py -q`

Expected: PASS, including a test that resumes after a simulated interruption.

## Task 5: Add persistence schema and checkpoint integration

**Files:**
- Create: `app/db/base.py`
- Create: `app/db/models.py`
- Create: `app/db/session.py`
- Create: `alembic.ini`
- Create: `alembic/env.py`
- Create: `alembic/versions/001_interview_harness.py`
- Create: `tests/db/test_persistence.py`
- Modify: `app/graph/workflow.py`

- [ ] **Step 1: Write persistence tests**

Verify creating a session, storing a resume with `expires_at`, storing a turn, storing an evaluation, and writing an `agent_run` with unique `(run_id, node_name, idempotency_key)`.

- [ ] **Step 2: Run tests against SQLite**

Run: `python -m pytest tests/db/test_persistence.py -q`

Expected: FAIL until SQLAlchemy models and migrations exist.

- [ ] **Step 3: Implement the schema**

Use UUID primary keys, UTC timestamps, JSONB for structured evaluation payloads, indexes on `session_id`, `run_id`, `expires_at`, and a unique constraint for idempotent node writes. Store resume text separately from raw upload metadata.

- [ ] **Step 4: Integrate a checkpointer**

Use SQLite for local tests and PostgreSQL through `langgraph-checkpoint-postgres` for deployment. Keep graph state JSON serializable and do not store model client objects in state.

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/db -q tests/graph/test_workflow.py -q`

Expected: PASS.

## Task 6: Replace question-bank RAG with evidence-oriented retrieval

**Files:**
- Create: `app/knowledge/contracts.py`
- Create: `app/knowledge/rubric_retriever.py`
- Create: `app/knowledge/question_selector.py`
- Create: `app/knowledge/evidence_retriever.py`
- Modify: `rag/retriever.py`
- Modify: `rag/indexer.py`
- Create: `tests/knowledge/test_question_selector.py`
- Create: `tests/knowledge/test_rubric_retriever.py`

- [ ] **Step 1: Write selection tests**

Verify that structured filters select questions by detected topic, stage, difficulty, and not-yet-asked status without requiring vector similarity.

- [ ] **Step 2: Write rubric retrieval tests**

Use a fake retriever and assert that each result contains `source`, `document_version`, `chunk_id`, and `score`.

- [ ] **Step 3: Implement the split**

Move question metadata and asked-state decisions to `question_selector`. Keep hybrid BM25/vector retrieval for technical knowledge, rubrics, common mistakes, and examples. Add metadata filters and source provenance to retriever results.

- [ ] **Step 4: Add report citation constraints**

The report builder may cite only the current answer, resume span, GitHub metadata if present, or retrieved rubric chunks. A missing source becomes an explicit `insufficient_evidence` gap.

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/knowledge -q`

Expected: PASS.

## Task 7: Implement answer evaluation and report generation

**Files:**
- Create: `app/evaluation/rubrics.py`
- Create: `app/evaluation/evaluator.py`
- Create: `app/evaluation/report_builder.py`
- Create: `tests/evaluation/test_evaluator.py`
- Create: `tests/evaluation/test_report_builder.py`

- [ ] **Step 1: Write evaluation fixtures**

Create deterministic fixtures for a vague project claim, a concrete project answer, a shallow Redis explanation, and a technically complete explanation.

- [ ] **Step 2: Write evaluation tests**

Assert that a vague project answer creates one merged “project evidence and technical proof” gap, while a complete answer creates no critical gap. Assert that the report includes original answer excerpt, gap reason, priority, and hint but not a full reference answer by default.

- [ ] **Step 3: Implement structured evaluation**

Use a Pydantic schema with `gap_type`, `evidence`, `missing_points`, `severity`, `is_core_gap`, `confidence`, and `source_refs`. Reject malformed model output and retry once with a repair prompt.

- [ ] **Step 4: Implement report ordering**

Order report items by core status, severity, confidence, and interview stage. Merge project and theory gaps when they describe the same unsupported project claim.

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/evaluation -q`

Expected: PASS.

## Task 8: Migrate the API without rewriting the frontend first

**Files:**
- Create: `app/api/app.py`
- Create: `app/api/routes/interview.py`
- Create: `app/api/routes/resume.py`
- Create: `app/api/schemas.py`
- Modify: `server.py`
- Create: `tests/api/test_interview_routes.py`

- [ ] **Step 1: Write API contract tests**

Cover resume upload, start interview, submit answer, stream event, get report, and health endpoints. Use dependency overrides for fake graph and fake persistence.

- [ ] **Step 2: Run tests to verify failure**

Run: `python -m pytest tests/api -q`

Expected: FAIL because the new routes do not exist.

- [ ] **Step 3: Implement routes around application services**

Expose `POST /api/v2/resumes`, `POST /api/v2/interviews`, `POST /api/v2/interviews/{session_id}/answers`, `GET /api/v2/interviews/{session_id}/events`, and `GET /api/v2/interviews/{session_id}/report`. Keep existing v1 routes unchanged until v2 is verified.

- [ ] **Step 4: Add expiry cleanup**

Run cleanup on a scheduled task or explicit maintenance command that deletes resume text and derived evidence after seven days while retaining only anonymized aggregate metrics.

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/api -q`

Expected: PASS.

## Task 9: Add reliability, observability, and evaluation commands

**Files:**
- Create: `app/runtime/reliability.py`
- Create: `app/observability.py`
- Create: `scripts/run_eval.py`
- Create: `scripts/cleanup_expired_resumes.py`
- Create: `tests/runtime/test_reliability.py`
- Create: `tests/test_observability.py`
- Create: `evals/cases/project-evidence.jsonl`
- Create: `evals/cases/technical-depth.jsonl`

- [ ] **Step 1: Write reliability tests**

Test transient model failure retries, permanent validation failure does not retry, timeout produces a typed error, and exhausted budget produces a partial report.

- [ ] **Step 2: Implement reliability wrapper**

Classify errors as `transient`, `rate_limited`, `timeout`, `invalid_output`, `permission_denied`, or `business_error`. Retry only the first three with bounded exponential backoff.

- [ ] **Step 3: Add OpenTelemetry spans and metrics**

Create spans for `interview.run`, `graph.node`, `llm.call`, `retrieval.query`, and `tool.call`. Record counters for run success/failure, gap types, retries, tokens, latency, and estimated cost.

- [ ] **Step 4: Add offline evaluation command**

`python scripts/run_eval.py --dataset evals/cases/project-evidence.jsonl` must print per-case pass/fail, gap-type precision, key-point coverage, and average latency/cost. It must use a fake model in CI and allow a real model through an explicit environment flag.

- [ ] **Step 5: Run reliability and evaluation tests**

Run: `python -m pytest tests -q` and `python scripts/run_eval.py --dataset evals/cases/project-evidence.jsonl --fake-model`

Expected: all tests pass and the evaluator prints deterministic metrics.

## Task 10: Deployment, documentation, and migration cleanup

**Files:**
- Create: `docker-compose.yml`
- Create: `Dockerfile`
- Create: `docs/architecture.md`
- Modify: `README.md`
- Modify: `requirements.txt`
- Create: `scripts/migrate_v1_data.py`

- [ ] **Step 1: Add local services**

Compose PostgreSQL, Redis, Qdrant, and the FastAPI service. Use health checks and environment variables; do not expose secrets in the compose file.

- [ ] **Step 2: Document the v2 flow**

Update README with startup commands, API examples, state graph, data ownership, failure behavior, evaluation commands, and the explicit statement that MCP is deferred.

- [ ] **Step 3: Add migration command**

Read legacy Redis resume keys and legacy chat history, write only non-expired resume metadata and session turns into the new schema, and print a count summary. Do not delete legacy keys automatically.

- [ ] **Step 4: Run the full verification set**

Run: `python -m pytest tests -q`, `python -m compileall app tests`, and `docker compose config`

Expected: tests pass, compilation succeeds, and Compose configuration validates.

- [ ] **Step 5: Commit the migration baseline**

```bash
git add docs/superpowers/specs docs/superpowers/plans pyproject.toml requirements.txt .env.example app tests alembic.ini alembic docker-compose.yml Dockerfile README.md
git commit -m "docs: design interview harness migration"
```

## Verification checklist before claiming completion

- [ ] A fake-model end-to-end interview completes without external API access.
- [ ] A core gap triggers at most two immediate follow-ups.
- [ ] A non-core gap is deferred to the report.
- [ ] A restart/resume test restores the same `thread_id` state.
- [ ] Duplicate node execution does not duplicate a turn or report item.
- [ ] Report items include original answer excerpts and hints.
- [ ] No report claims “dishonesty” or “fake project”; unsupported claims are labeled insufficient evidence.
- [ ] Resume data expires after seven days.
- [ ] RAG results carry provenance metadata.
- [ ] MCP remains outside the core workflow in this phase.
