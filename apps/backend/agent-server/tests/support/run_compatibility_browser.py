from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys
import tempfile

from langgraph_sdk import get_sync_client

AGENT_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = AGENT_ROOT.parents[2]
DESKTOP_ROOT = REPO_ROOT / "apps" / "desktop"
sys.path.insert(0, str(AGENT_ROOT))

from tests.support.agent_server_process import (  # noqa: E402
    run_owned_test_command,
    running_agent_server,
    stage_fixture_application,
)


def main() -> int:
    playwright_args = sys.argv[1:]
    with tempfile.TemporaryDirectory(prefix="phase0-approval-") as directory:
        application = stage_fixture_application(
            Path(directory),
            fixture_root=AGENT_ROOT / "tests" / "fixtures",
            fixture_names=(
                "phase0_admission.py",
                "phase0_contract_agent.py",
                "phase0_http_app.py",
                "phase0_security.py",
                "phase0_interrupt_agent.py",
                "phase0_grant_agent.py",
            ),
            config_name="phase0.langgraph.json",
        )
        with running_agent_server(
            application,
            workspace_root=AGENT_ROOT,
            config_name="phase0.langgraph.json",
        ) as server:
            environment = dict(os.environ)
            for name in ("PHASE0_INTERNAL_TOKEN", "PHASE0_CONTROL_TOKEN"):
                environment.pop(name, None)
            environment["NEXT_PUBLIC_PHASE0_AGENT_SERVER_URL"] = server.url
            environment["NEXT_PUBLIC_PHASE0_UI_TOKEN"] = server.ui_token
            pnpm = shutil.which("pnpm.cmd" if os.name == "nt" else "pnpm")
            if pnpm is None:
                raise RuntimeError("pnpm is required")
            exit_code = run_owned_test_command(
                [
                    pnpm,
                    "exec",
                    "playwright",
                    "test",
                    *playwright_args,
                    "--config",
                    "playwright.compatibility.config.ts",
                ],
                cwd=DESKTOP_ROOT,
                env=environment,
                timeout=300,
                inherit_environment=False,
            )
            if exit_code:
                client = get_sync_client(
                    url=server.url,
                    headers={"authorization": "Bearer " + server.internal_token},
                )
                thread_summaries = []
                for thread in client.threads.search(limit=10):
                    state = client.threads.get_state(thread["thread_id"])
                    interrupt_count = sum(
                        len(task.get("interrupts", []))
                        for task in state.get("tasks", [])
                        if isinstance(task, dict)
                    )
                    thread_summaries.append(
                        {"thread_id": thread["thread_id"], "interrupt_count": interrupt_count}
                    )
                print(f"Agent Server interrupt state: {thread_summaries}")
                diagnostics = server.output_path.read_text(
                    encoding="utf-8", errors="replace"
                )
                for token in (
                    server.internal_token,
                    server.ui_token,
                    server.control_token,
                ):
                    diagnostics = diagnostics.replace(token, "<redacted>")
                print("Agent Server diagnostics:")
                print("\n".join(diagnostics.splitlines()[-80:]))
            return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
