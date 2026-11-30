from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[3]


def test_business_api_entrypoint_does_not_import_agent(tmp_path: Path) -> None:
    environment = os.environ | {
        "DATABASE_URL": "postgresql+psycopg://fixture@127.0.0.1/postgres",
        "API_SERVER_DATA_DIR": str(tmp_path),
        "API_SERVER_ALLOWED_ORIGINS": '["http://localhost:3000"]',
        "API_SERVER_PUBLIC_TOKEN": "a" * 64,
        "API_SERVER_TAURI_TOKEN": "b" * 64,
        "API_SERVER_AGENT_TOKEN": "c" * 64,
    }
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import importlib.util, sys; "
            "assert importlib.util.find_spec('src.interfaces.api.main') is not None, "
            "'business API entrypoint is missing'; "
            "from src.interfaces.api.main import app; "
            "assert app.openapi()['paths']['/api/v1/workspaces']; "
            "assert not any(name == 'src.agent' or name.startswith('src.agent.') "
            "for name in sys.modules)",
        ],
        cwd=BACKEND,
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 0, result.stderr
