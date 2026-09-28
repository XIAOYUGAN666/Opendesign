# Phase 5 Tauri acceptance checklist

Execution date: 2026-09-12  
Branch: `005-desktop-agent-product`

This record contains only non-secret, non-identifying acceptance evidence. It
intentionally omits credentials, sandbox identifiers, database passwords, and
raw local paths.

## Completed observations

- [x] A fresh Tauri session presented **Request approval** initially; no false
      Full Access visual state was observed.
- [x] The Full Access confirmation dialog displayed the online-E2B-only and
      Workspace-boundary constraints, the lack of Windows-host/secret access, the
      absence of ordinary review, and the cleanup-ambiguity stop condition.
- [x] Initial keyboard focus was on Cancel. Cancelling emitted no profile update
      command and returned to Request approval.
- [x] Confirming Full Access showed the persistent high-risk visual state.
- [x] A real workspace run in Full Access made one harmless fixture Workspace
      change and one HTTPS HEAD request. The resulting Workspace change was applied
      by the local API service; the visible response reported HTTP 200. The run
      completed normally and its online generation was deleted and confirmed absent
      from the owning lifecycle logs.
- [x] The same Workspace then completed a second Full Access online run. It made a
      second harmless Workspace file change and a second HTTPS HEAD request with
      HTTP 200; the lifecycle log showed a separate create/delete cycle for the
      newer generation.
- [x] The Full Access visual state persisted through a complete app restart.
- [x] A subsequent profile transition from Full Access to Request approval
      completed, and the Full Access visual state disappeared only after that
      transition completed.
- [x] The disposable PostgreSQL containers, test listeners, and marked fixture
      workspaces were removed, and the known temporary API data directories were
      removed. No production database, workspace, or source file was used as a test
      target.

## Explicit limitations

- [ ] A real busy-transition interaction was not forced because the harness has
      no production-safe hook for holding a lease; deterministic integration tests
      remain the evidence for this case.
