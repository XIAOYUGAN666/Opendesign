import json
import shutil
import subprocess
from uuid import uuid4

import pytest

from src.modules.attachments.extraction import run_extraction_process


def test_real_container_enforces_offline_memory_disk_and_no_secrets(tmp_path, monkeypatch):
    import os

    from src.modules.attachments.extraction import CONVERSION_IMAGE

    real_popen = subprocess.Popen
    captured = []

    def capture(command, *args, **kwargs):
        if "run" in command:
            captured.append(command)
        return real_popen(command, *args, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", capture)
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-reach-worker")
    source, target = tmp_path / "source", tmp_path / "out.md"
    source.write_bytes(b"<p>probe</p>")
    run_extraction_process(
        source, target, filename="probe.html", mime_type="text/html", timeout_seconds=60
    )
    command = list(captured[0][: captured[0].index(CONVERSION_IMAGE)])
    command.remove("--entrypoint=/usr/bin/timeout")
    command[command.index("--name") + 1] = "attachment-extraction-test-" + uuid4().hex
    code = """
import json, os, pathlib, socket
result = {"secret": "OPENAI_API_KEY" in os.environ,
          "memory": pathlib.Path("/sys/fs/cgroup/memory.max").read_text().strip(),
          "pids": pathlib.Path("/sys/fs/cgroup/pids.max").read_text().strip()}
try:
    socket.create_connection(("1.1.1.1", 80), timeout=0.2)
    result["offline"] = False
except OSError:
    result["offline"] = True
try:
    for n in range(10):
        pathlib.Path(f"/tmp/fill-{n}").write_bytes(b"x" * (8 * 1024 * 1024))
    result["disk_limited"] = False
except OSError:
    result["disk_limited"] = True
print(json.dumps(result))
"""
    command += ["--entrypoint", "python", CONVERSION_IMAGE, "-c", code]
    result = subprocess.run(
        command,
        input=b"",
        capture_output=True,
        timeout=30,
        env={key: os.environ[key] for key in ("PATH", "SystemRoot", "TEMP") if key in os.environ},
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    assert json.loads(result.stdout) == {
        "secret": False,
        "memory": "1073741824",
        "pids": "64",
        "offline": True,
        "disk_limited": True,
    }


@pytest.mark.skipif(not shutil.which("docker"), reason="Docker is required for bounded extraction")
def test_real_offline_container_converts_without_provider_credentials(tmp_path, monkeypatch):
    marker = "private-provider-token-must-not-be-in-child"
    monkeypatch.setenv("OPENAI_API_KEY", marker)
    source, target = tmp_path / "source", tmp_path / "content.md"
    source.write_bytes(b"<h1>known isolated conversion</h1>")
    run_extraction_process(
        source, target, filename="known.html", mime_type="text/html", timeout_seconds=60
    )
    assert "known isolated conversion" in target.read_text(encoding="utf-8")
    assert marker not in target.read_text(encoding="utf-8")
    assert source.read_bytes() == b"<h1>known isolated conversion</h1>"


def test_timeout_removes_only_owned_child(tmp_path):
    from src.modules.attachments.exceptions import ExtractionTimeout

    source, target = tmp_path / "source", tmp_path / "content.md"
    source.write_bytes(b"<p>timeout</p>")
    with pytest.raises(ExtractionTimeout):
        run_extraction_process(
            source, target, filename="known.html", mime_type="text/html", timeout_seconds=0.001
        )
    assert not target.exists()


def test_container_has_an_independent_wall_clock_deadline():
    from src.modules.attachments.extraction import CONVERSION_IMAGE

    # Same in-container supervisor as production, independent of the API's timer.
    result = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "--network=none",
            "--entrypoint=/usr/bin/timeout",
            CONVERSION_IMAGE,
            "--signal=KILL",
            "0.2s",
            "python",
            "-c",
            "import time; time.sleep(30)",
        ],
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 137
