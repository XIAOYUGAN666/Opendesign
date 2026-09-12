# Plugin Provider documentation

Status: the RFEM managed runtime has 121 passing deterministic tests, including real isolated-process MCP discovery/introspection. Signed packaging, Tauri Host and real RFEM acceptance remain incomplete.

- [Architecture](architecture.md): Provider ownership, bootstrap, MCP, execution recovery and verification.
- [ADR 0013](../../../../docs/architecture/adr/0013-use-tauri-hosted-plugin-runtime.md): Host, Agent and Provider target boundary.
- [Current status](../../../../docs/status.md): implemented capabilities and evidence.
- [Package rules](../AGENTS.md): instructions for this subtree.

Each future `plugins/<package-id>` is an independent deployable project. Package-specific setup and provenance belong beside its source; this directory is not a shared Python project.
