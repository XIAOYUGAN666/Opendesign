# Admin Workbench Implementation Plan

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the admin route from a static placeholder into a usable local operations workbench.

**Architecture:** The React admin feature will call FastAPI routes mounted into the LangGraph Agent Server through `langgraph.json` `http.app`, defaulting to `http://127.0.0.1:2024`. LangGraph remains responsible for chat and streaming while `/api/admin/*` provides local operations endpoints without shadowing `/threads` or `/runs`. Admin data loading, actions, and error states stay inside `src/features/admin`.

**Tech Stack:** React, TypeScript, Vitest, Testing Library, FastAPI, SQLite-backed admin store.

---

### Task 1: Frontend Admin Workbench

**Files:**
- Create: `src/features/admin/api.ts`
- Modify: `src/features/admin/pages/AdminPage.tsx`
- Modify: `src/main.css`
- Test: `src/test/dlubal-rfem-ui.test.tsx`

- [ ] Write failing tests that expect AdminPage to load sources, index jobs, RFEM config, tool policies, audit logs, and trigger scan/rebuild actions.
- [ ] Run the focused Vitest file and confirm the new tests fail because the page is still static.
- [ ] Implement a small admin API client with typed responses and a default `VITE_OPENDESIGN_ADMIN_API_URL || VITE_LANGGRAPH_API_URL || http://127.0.0.1:2024`.
- [ ] Replace static cards with real sections, tables, loading/error states, and action buttons.
- [ ] Run the focused Vitest file and confirm it passes.

### Task 2: Backend Admin API Polish

**Files:**
- Modify: `backend/main.py`
- Modify: `backend/app/knowledge/store.py`
- Test: `backend/tests/test_admin_api.py`

- [ ] Add tests for RFEM MCP connection-test response shape and audit listing.
- [ ] Run the focused pytest file and confirm the new test fails before implementation.
- [ ] Add `POST /api/admin/mcp/rfem/test` with a bounded local connectivity probe.
- [ ] Return audit logs from `KnowledgeAdminStore` instead of a hard-coded empty list.
- [ ] Run the focused pytest file and confirm it passes.

### Task 3: Local Run Script and Verification

**Files:**
- Modify: `package.json`

- [ ] Configure `langgraph.json` `http.app` so `npm run agent:dev` serves `/api/admin/*` on `127.0.0.1:2024`.
- [ ] Run frontend tests, backend admin tests, and TypeScript build.
- [ ] Report any remaining gaps without claiming unverified success.
