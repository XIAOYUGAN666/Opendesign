# E2E Real Chain Execution Guide

This directory stores real dependency and real data end-to-end tests for the desktop agent runtime.

## Run policy
- Do not use mocked tool outputs in this directory.
- Execute against reachable MCP services and real model providers.
- Preserve deterministic test inputs when possible.

## Evidence format
For each e2e case, keep the following evidence in the test output or artifacts:
1. Input prompt and runtime config digest.
2. Ordered event sequence (task.started -> step.progress -> tool_call.* -> final.answer/error).
3. Final answer summary and citations summary.
4. Retry and recovery trace if failure occurs.

## Naming convention
- Use file names: test_<scenario>_real.py
- Include scenario id and acceptance target in test docstring.

## Minimal command
```powershell
cd backend
.\\.venv\\Scripts\\python.exe -m pytest tests/e2e -q
```
