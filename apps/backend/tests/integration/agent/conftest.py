from pathlib import Path

import pytest

from tests.support.agent_server_process import (
    running_agent_server,
    stage_fixture_application,
)


AGENT_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_ROOT = AGENT_ROOT / "tests" / "fixtures"


@pytest.fixture
def phase0_application(tmp_path: Path) -> Path:
    names = (
        "phase0_admission.py",
        "phase0_contract_agent.py",
        "phase0_http_app.py",
        "phase0_security.py",
        "phase0_grant_agent.py",
        "phase0_interrupt_agent.py",
    )
    return stage_fixture_application(
        tmp_path / "application",
        fixture_root=FIXTURE_ROOT,
        fixture_names=tuple(name for name in names if (FIXTURE_ROOT / name).is_file()),
        config_name="phase0.langgraph.json",
    )


@pytest.fixture
def phase0_server(phase0_application: Path):
    with running_agent_server(
        phase0_application,
        workspace_root=AGENT_ROOT,
        config_name="phase0.langgraph.json",
    ) as server:
        yield server
