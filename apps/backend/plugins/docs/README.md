# Plugin Provider documentation

Status: RFEM P1 is implemented and verified across the self-contained signed artifact, Tauri Host installation/lifecycle, Agent MCP discovery and all eight real RFEM tools. P2 signed skills and P3 staged update/recovery remain unimplemented.

- [Architecture](architecture.md): Provider ownership, bootstrap, MCP, execution recovery and verification.
- [ADR 0013](../../../../docs/architecture/adr/0013-use-tauri-hosted-plugin-runtime.md): Host, Agent and Provider target boundary.
- [Current status](../../../../docs/status.md): implemented capabilities and evidence.
- [Package rules](../AGENTS.md): instructions for this subtree.

Each future `plugins/<package-id>` is an independent deployable project. Package-specific setup and provenance belong beside its source; this directory is not a shared Python project.
