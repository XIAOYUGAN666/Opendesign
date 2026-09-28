# Phase 4 permission-profile real Tauri checklist

Date: 2026-09-11  
Branch: `005-desktop-agent-product`

## Scope and isolated resources

The acceptance run used two separately named, disposable PostgreSQL databases
and roles, a Tauri-test-only absolute temp data directory, a real API child, a
real Agent child, and the debug-only localhost Tauri MCP bridge. The API
launcher accepted the test database only through its debug test override and
only as the API child's `DATABASE_URL`; neither the test database URL nor the
data directory entered the WebView or Agent child.

Both acceptance databases and roles were dropped after the run. The temporary
data directory was removed after its resolved path was checked. Final database
and role queries both returned zero matching `api_server_test_*` resources.

## WebView observations

- The initial selector rendered `请求批准` as the authoritative Ask profile at
  revision 1; it did not use browser storage or `runConfig`.
- Selecting `帮我批准` advanced the record, then a complete desktop shutdown and
  a new Tauri process restored `帮我批准` as selected. The launch command used
  `langgraph dev --no-reload`, preventing local persistence files from causing
  a watcher restart; Tauri grants the Agent child five seconds for graceful
  persistence shutdown.
- Returning to `请求批准` advanced the record again. A deliberately stale
  update was rejected with the safe `PERMISSION_PROFILE_CONFLICT` category and
  did not overwrite the current profile.
- `完全访问权限` was visible but disabled and explained that Phase 5 online
  sandbox generation switching is required. No Approval Card or user-resume
  presentation appeared.
- The native desktop window and the WebView accessibility tree both rendered
  the same Chinese selector, including the disabled Full Access explanation.

## Independent real gates

- The structured reviewer live test made one billable configured-provider call
  and returned one schema-valid terminal result: `1 passed in 7.41s`.
- The offline E2B permission and Workspace execution live tests passed together:
  `2 passed in 74.07s`. They use marked fixture content, keep internet access
  disabled, and kill every test-owned sandbox in `finally`.

## Boundaries retained

This checklist proves the Phase 4 Ask/Auto control path, restart persistence,
safe stale-update behavior, and Full Access fail-closed presentation. It does
not add Phase 5 online generation or Full Access transition, Phase 6 Approval
Card/user resume, MCP/RFEM production execution, or production packaging.
