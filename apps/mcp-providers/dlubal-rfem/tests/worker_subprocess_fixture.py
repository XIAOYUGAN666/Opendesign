from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1]))

from dlubal_rfem_mcp.script_runner import WorkerRequest
from dlubal_rfem_mcp.worker import execute_request


class FixtureGeneralSettings:
    GLOBAL_AXES_ORIENTATION_ZUP = "ZUP"

    def __init__(self) -> None:
        self.global_axes_orientation = "ZUP"


class FixtureRfem:
    class BaseData:
        GeneralSettings = FixtureGeneralSettings


class FixtureApp:
    def get_base_data(self):
        return SimpleNamespace(general_settings=FixtureGeneralSettings())

    def pollute(self) -> None:
        os.environ["RFEM_WORKER_POLLUTION"] = "child-only"


class FixtureSession:
    @contextmanager
    def connection(self, *, cleanup_warnings):
        del cleanup_warnings
        yield FixtureApp()


def main() -> int:
    request = WorkerRequest.model_validate_json(sys.stdin.read())
    response = execute_request(
        request,
        session=FixtureSession(),
        rfem_module=FixtureRfem,
        common_module=SimpleNamespace(),
    )
    sys.stdout.write(response.model_dump_json(by_alias=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
