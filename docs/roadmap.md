# Roadmap

The roadmap describes outcomes and their acceptance evidence. It does not make a target state part of current product status.

## Now

### Desktop-managed local runtime

**Gap:** The workbench reaches an independently started Agent Server, while the existing local lifecycle control plane is not connected to the current user path. Shutdown, recovery, and runtime readiness are not a complete product loop.

**Evidence of completion:** From one supported Desktop flow, a user can start, observe, recover, and stop the approved local runtime units; process state comes from the owning runtime, failures remain attributable, and application exit leaves no unmanaged child processes.

### Verifiable RFEM reference vertical

**Gap:** The RFEM adapter has contract and failure-path tests, but there is no repeatable real-software evidence for the full intent-to-postcondition path.

**Evidence of completion:** A documented, repeatable scenario starts from user intent, inspects the live model, obtains any required approval, performs the RFEM operation, re-queries authoritative state, and records the verified engineering postconditions and failure recovery behavior.

### Trustworthy complete verification

**Gap:** The canonical unit checks are split across runtime units, and the latest full Tauri test run is not passing.

**Evidence of completion:** The documented verification entry point reports every required check accurately, all required automated suites complete cleanly on the supported environment, and environment-dependent end-to-end evidence is clearly separated from mocked or contract tests.

## Next

### Second engineering vertical

**Gap:** RFEM is the only real engineering-software vertical, so reuse across domains has not been demonstrated.

**Evidence of completion:** A second, materially different engineering workflow reuses the workbench's intent, review, execution, recovery, and verification model while keeping domain contracts and authoritative state within its own adapter boundary.

### Windows distribution without development-workspace coupling

**Gap:** Current local processes resolve repository environments and paths, and the Desktop package does not contain or manage production runtime artifacts.

**Evidence of completion:** A clean supported Windows installation can install, launch, update, diagnose, and remove the workbench and its approved local runtimes without a source checkout or developer-created environment.

### Durable engineering context with an explicit data boundary

**Gap:** Durable project context has no approved ownership, lifecycle, privacy, retention, or deletion contract.

**Evidence of completion:** An accepted boundary decision identifies authoritative sources, ownership, access, retention, export, and deletion semantics; recovery and privacy behavior are verified before durable context is presented as available.

## Later

### Broader engineering-domain coverage

**Gap:** The common workbench model has only been tested against the reference verticals completed by that stage.

**Evidence of completion:** Additional verticals are selected from validated user needs and demonstrate reuse without weakening domain-specific contracts, review, or verification.

### Collaboration based on validated workflows

**Gap:** Individual local work is the current product focus, and no evidence-backed collaboration contract has been established.

**Evidence of completion:** Validated workflows define who may review, resume, share, and accept work, with attributable actions and preserved engineering evidence across collaborators.

### Deployment choices based on validated constraints

**Gap:** Deployment beyond the local-first workbench has not been justified by verified user, security, or operational needs.

**Evidence of completion:** Any additional deployment form follows measured needs, retains clear data and execution ownership, and meets defined security, recovery, and operability evidence.
