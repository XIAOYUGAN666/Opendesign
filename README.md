# OpenDesign

OpenDesign is a local-first agent workbench that turns an engineer's intent into reviewable, recoverable, and verifiable operations and results in engineering software.

The project is under active development. Its current reference vertical is structural engineering with RFEM, while the product direction is a reusable workbench across engineering domains. The chat path and the individual local runtime units exist, but Desktop-managed runtime integration and a self-contained Windows distribution are incomplete.

## Current runtime units

- The Desktop Host provides the workbench interface and a local process-control plane.
- Agent Server owns task execution, runtime context, tool selection, state, and approval/resume behavior.
- MCP Providers adapt real engineering software; Dlubal RFEM is the only implemented Provider today.

## Start developing

Begin with [Development setup](docs/development/setup.md), then use the [Testing matrix](docs/development/testing.md) to verify the unit you change. The current setup is a multi-process local development environment and may require RFEM plus model credentials depending on the path being exercised.

## Project guide

- [Product](docs/product.md) — who OpenDesign serves and the value it aims to deliver.
- [Current status](docs/status.md) — evidence-backed capability maturity and known limits.
- [Current architecture](docs/architecture/overview.md) — runtime boundaries, communication, and state ownership.
- [Development setup](docs/development/setup.md) — prerequisites, environments, and startup.
- [Testing](docs/development/testing.md) — canonical verification commands and the latest audit snapshot.
- [Documentation map](docs/README.md) — all permanent documentation and update rules.
