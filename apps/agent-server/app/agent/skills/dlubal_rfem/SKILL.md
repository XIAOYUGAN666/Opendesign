---
name: dlubal-rfem
description: Use when a task involves Dlubal RFEM modeling, reading, calculation, export, or provider state.
---

# Dlubal RFEM

## Purpose

Use this skill to work with Dlubal RFEM as an external stateful engineering application.

## Core Rules

- Treat RFEM as external mutable software state.
- Read RFEM provider state before write, execute, export, close, overwrite, or destructive actions.
- Load RFEM tool schema when the action requires concrete tool arguments.
- RFEM side-effect tools must go through the governed executor.
- Do not add loads, supports, calculations, reports, or exports unless the user asks.
- Disclose assumptions used to create or modify RFEM objects.
- After execution, read RFEM state back and verify created or modified objects.
- If RFEM is unavailable, report the blocker clearly.

## Generic Workflow

1. Identify whether the user intent targets RFEM.
2. Load RFEM tool schema and current provider state.
3. Build a candidate RFEM action with assumptions.
4. Let the harness run preflight, risk policy, approval, and governed execution.
5. Verify the result by reading RFEM state after execution.
6. Summarize actions performed, assumptions, and excluded scope.

## Boundaries

This skill does not define approval policy, risk policy, LangGraph interrupts, assistant-ui behavior, structural code checks, or professional design defaults.
