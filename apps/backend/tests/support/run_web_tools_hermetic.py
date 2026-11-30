"""Fixed, disposable entry point for web-tool integration acceptance.

Run from the Agent workspace with its own interpreter:
    python -m tests.support.run_web_tools_hermetic --phase isolation
    python -m tests.support.run_web_tools_hermetic --phase startup
    python -m tests.support.run_web_tools_hermetic --phase acceptance
    python -m tests.support.run_web_tools_hermetic --phase boundary
    python -m tests.support.run_web_tools_hermetic --phase browser

Startup/acceptance create one owned, cached-image PostgreSQL container; they
never use an operator database. The runner does not accept arbitrary commands.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

from tests.support.web_tools_hermetic_guard import _EGRESS_GUARD, _OWNED_LOG_FILES, _minimal_environment, _redact_owned_output


ROOT = Path(__file__).resolve().parents[2]
WEB_TEST = ROOT / "tests/integration/agent/test_web_tools_roundtrip.py"
OWNER_TEST = ROOT / "tests/agent/test_agent_server_process.py"
BOUNDARY_TEST = ROOT / "tests/agent/test_approval_resume_boundary.py"
RUN_REQUEST_TEST = ROOT / "tests/agent/test_run_requests.py"
PHASE_FILTERS = {
    "isolation": "guard_loaded or langgraph_validation_isolation or api_isolation_does_not_read or agent_child_environment or preimport_egress_guard or async_httpx_guard or child_roles or agent_import_blocks or api_launch_wrapper or owned_tail_capture or owned_timeout_streams",
    "startup": "isolated_stack_startup_only",
    "acceptance": "search_fetch_approval_resume_roundtrip or web_parallel_claim_cancel_and_scope_isolation or frozen_intent_after_interrupt_and_new_run",
    "boundary": "",
    "browser": "web_browser_against_official_stack",
}
_monotonic = time.monotonic
_sleep = time.sleep
# Two credential assemblies reuse a stack per module parameter. The measured
# startup-only case takes about 61s; the HTTP matrix adds the real 30s reviewer
# deadline, races and cancellation. Keep a fixed total bound without dropping cases.
_PHASE_TIMEOUTS = {"isolation": 240, "boundary": 240, "startup": 240, "acceptance": 600,
                   # Existing Webpack readiness is 180s; three browser cases
                   # have 180s each, plus measured 61s stack setup and cleanup.
                   "browser": 900}


def _run_docker(args: list[str], *, env: dict[str, str], timeout: float = 30) -> str:
    result = subprocess.run(
        ["docker", *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, errors="replace", timeout=timeout, check=False,
    )
    if result.returncode:
        raise RuntimeError(f"test-owned Docker operation failed: {args[0]}")
    return result.stdout.strip()


def _container_ids(env: dict[str, str]) -> set[str]:
    return set(_run_docker(["ps", "-a", "--no-trunc", "--format", "{{.ID}}"], env=env).splitlines())


def _wait_database_ready(container_id: str, *, env: dict[str, str], budget: float = 30, per_attempt: float = 2) -> None:
    deadline = _monotonic() + budget
    while True:
        remaining = deadline - _monotonic()
        if remaining <= 0:
            raise TimeoutError("test database did not become ready")
        try:
            check = subprocess.run(
                ["docker", "exec", container_id, "pg_isready", "-U", "postgres"],
                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=min(per_attempt, remaining),
            )
            if check.returncode == 0:
                return
        except subprocess.TimeoutExpired:
            pass
        remaining = deadline - _monotonic()
        if remaining <= 0:
            raise TimeoutError("test database did not become ready")
        _sleep(min(.1, remaining))


@contextmanager
def _owned_postgres(base_env: dict[str, str]):
    baseline = _container_ids(base_env)
    print("container baseline IDs: " + ",".join(sorted(baseline)))
    container_id = None
    container_name = f"codex-web-tool-test-{uuid4().hex}"
    secret = secrets.token_hex(16)
    try:
        image = _run_docker(["image", "inspect", "postgres:18", "--format", "{{.Id}}"], env=base_env)
        docker_env = {**base_env, "POSTGRES_PASSWORD": secret}
        container_id = _run_docker([
            "run", "--detach", "--pull=never", "--name", container_name,
            "--label", "codex.task=web-tool-acceptance", "--env", "POSTGRES_PASSWORD",
            "--publish", "127.0.0.1::5432", "--tmpfs", "/var/lib/postgresql", "postgres:18",
        ], env=docker_env)
        print("test-owned container ID: " + container_id)
        metadata = json.loads(_run_docker(["inspect", container_id, "--format", "{{json .}}"], env=base_env))
        bindings = metadata["NetworkSettings"]["Ports"]["5432/tcp"]
        if (metadata["Image"] != image or metadata["Mounts"]
                or "/var/lib/postgresql" not in metadata["HostConfig"]["Tmpfs"]
                or metadata["Config"]["Labels"].get("codex.task") != "web-tool-acceptance"
                or len(bindings) != 1 or bindings[0]["HostIp"] != "127.0.0.1"):
            raise RuntimeError("test database isolation verification failed")
        port = int(bindings[0]["HostPort"])
        _wait_database_ready(container_id, env=base_env)
        yield port, secret
    finally:
        if container_id is None:
            for _ in range(10):
                try:
                    candidate = _run_docker(["inspect", container_name, "--format", "{{.Id}}"], env=base_env)
                except RuntimeError:
                    time.sleep(.1)
                else:
                    container_id = candidate
                    break
        if container_id is not None:
            label = _run_docker(["inspect", container_id, "--format", '{{index .Config.Labels "codex.task"}}'], env=base_env)
            if label != "web-tool-acceptance":
                raise RuntimeError("refusing to remove an unowned test container")
            _run_docker(["rm", "--force", container_id], env=base_env)
            print("test-owned container removed")
        if _container_ids(base_env) != baseline:
            raise RuntimeError("container baseline changed during test")
        print(f"other container IDs unchanged: {len(baseline)}")


def _summarize(output: str) -> str:
    """Keep test node IDs and counts, never raw locals or subprocess output."""
    lines = []
    for line in output.splitlines():
        match = re.search(r"WEB_TEST (?:PASS|FAIL|SKIP|ERROR) [^\s]+(?: category=[A-Za-z_.]+)?|WEB_TEST RESULT exit=\d+", line)
        if match:
            lines.append(match.group())
    return "\n".join(lines) or "pytest did not produce a recognizable summary"


def _pytest_in_job(phase: str, directory: Path, env: dict[str, str], *, ownership: bool = False) -> int:
    output_path = directory / ("ownership-output.txt" if ownership else "pytest-output.txt")
    target = OWNER_TEST if ownership else BOUNDARY_TEST if phase == "boundary" else WEB_TEST
    selection = ("api_fixture_stops_only_recorded_tree or api_fixture_reports_incomplete_cleanup or "
                 "direct_web_fixture_skips_before_importing_runtime or "
                 "hermetic_readiness or api_role_launch or hermetic_job_ambiguity or "
                 "hermetic_confirmed_job_contains_and_cleans_temp_root or "
                 "hermetic_diagnostics_keep_types_and_frames_without_secret_text or "
                 "hermetic_diagnostic_publish_failure_retains_root or "
                 "hermetic_published_diagnostics_redact_canaries or "
                 "hermetic_diagnostics_preserve_each_source_against_later_long_tail or "
                 "hermetic_diagnostics_reject_incomplete_capture or "
                 "hermetic_pytest_failure_retains_sanitized_traceback or "
                 "windows_process_query_preserves_unicode_identity or "
                 "windows_capture_failure_stops_original_root_and_reports_unknown_tree or "
                 "windows_force_cleanup_terminates_only_the_verified_open_handle or "
                 "windows_matching_rejects_same_command_with_different_creation_time or "
                 "owned_command_timeout_cleans_descendants or owned_command_interrupt_cleans_descendants") if ownership else PHASE_FILTERS[phase]
    targets = [str(target), *([str(RUN_REQUEST_TEST)] if phase == "boundary" else [])]
    test_args = ["-q", "--tb=no", "--no-summary", "--disable-warnings", "--show-capture=no",
                 "--basetemp", str(directory / "tmp" / "pytest"), *targets, "-k", selection]
    script = (
        "import contextlib, io, pathlib, pytest, sys, tempfile, traceback\n"
        "from tests.support import web_tools_hermetic_guard as guard\n"
        "class SafeReporter:\n"
        "    skipped = 0\n"
        "    def pytest_runtest_logreport(self, report):\n"
        "        if report.when == 'call' or (report.when != 'call' and report.outcome != 'passed'):\n"
        "            label = {'passed':'PASS', 'failed':'FAIL', 'skipped':'SKIP'}[report.outcome]\n"
        "            if report.skipped: self.skipped += 1\n"
        "            message = str(getattr(getattr(report.longrepr, 'reprcrash', None), 'message', ''))\n"
        "            import re\n"
        "            category = re.match(r'([A-Za-z_.]+(?:Error|Exception|Failure))(?::|$)', message)\n"
        "            if not category and message.startswith('assert '): category = re.match(r'(assert)', message)\n"
        "            suffix = ' category=' + category.group(1) if category else ''\n"
        "            print('WEB_TEST ' + label + ' ' + report.nodeid + suffix)\n"
        "    def pytest_collectreport(self, report):\n"
        "        if report.failed: print('WEB_TEST ERROR ' + report.nodeid)\n"
        "        if report.skipped:\n"
        "            self.skipped += 1\n"
        "            print('WEB_TEST SKIP ' + report.nodeid)\n"
        "    def pytest_exception_interact(self, node, call, report):\n"
        "        error = call.excinfo.value\n"
        "        out.write('WEB_DIAGNOSTIC ' + node.nodeid + '\\n')\n"
        "        text = ''.join(traceback.format_exception(type(error), error, error.__traceback__))\n"
        "        out.write(guard._redact_owned_output(text, secrets=guard._OWNED_SECRETS, private_prefixes=(str(pathlib.Path(guard.__file__).resolve().parents[5]), str(pathlib.Path.home()), tempfile.gettempdir())) + '\\n')\n"
        "        chain = error\n"
        "        seen = set()\n"
        "        while chain is not None and id(chain) not in seen and len(seen) < 8:\n"
        "            seen.add(id(chain))\n"
        "            if type(chain).__name__ == 'OwnedDiagnosticCaptureError': out.write('WEB_CAPTURE_FAILED\\n')\n"
        "            chain = chain.__cause__ or chain.__context__\n"
        "out = io.StringIO()\n"
        "with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):\n"
        "    reporter = SafeReporter()\n"
        "    result = pytest.main(sys.argv[2:], plugins=[reporter])\n"
        "    if not result and reporter.skipped: result = 2\n"
        "    print('WEB_TEST RESULT exit=' + str(int(result)))\n"
        "safe = guard._redact_owned_output(out.getvalue(), secrets=guard._OWNED_SECRETS, private_prefixes=(str(pathlib.Path(guard.__file__).resolve().parents[5]), str(pathlib.Path.home()), tempfile.gettempdir()))\n"
        "pathlib.Path(sys.argv[1]).write_text(safe, encoding='utf-8')\n"
        "raise SystemExit(result)\n"
    )
    args = [sys.executable, "-c", script, str(output_path), *test_args]
    if os.name == "nt":
        from tests.support.windows_job import run_in_job

        code = run_in_job(args, cwd=directory, env=env, timeout=_PHASE_TIMEOUTS[phase])
    else:
        raise RuntimeError("hermetic web acceptance requires the Windows test Job")
    output = output_path.read_text(encoding="utf-8", errors="replace") if output_path.exists() else ""
    print(_summarize(output))
    return code


def _publish_owned_diagnostics(directory: Path, secret: str | None) -> Path:
    """Publish bounded, already-sanitized test output before deleting its root."""
    pytest_output = directory / "pytest-output.txt"
    if not pytest_output.is_file():
        raise RuntimeError("test-owned diagnostic output unavailable")
    test_text = pytest_output.read_text(encoding="utf-8", errors="replace")
    if "WEB_CAPTURE_FAILED" in test_text:
        raise RuntimeError("test-owned diagnostic capture incomplete")
    sections = [("pytest", test_text)]
    ownership_output = directory / "ownership-output.txt"
    if ownership_output.is_file():
        sections.append(("ownership pytest", ownership_output.read_text(encoding="utf-8", errors="replace")))
    for label, name in _OWNED_LOG_FILES.items():
        path = directory / name
        if path.is_file():
            sections.append((label, path.read_text(encoding="utf-8", errors="replace")))
    safe = "\n".join(
        f"--- {label} ---\n" + _redact_owned_output(
            text, secrets={secret} if secret else set(),
            private_prefixes=(str(ROOT.parents[1]), str(Path.home()), str(directory)),
        )
        for label, text in sections
    )
    scratch = ROOT.parents[1] / ".superpowers" / "sdd" / "2026-11-07-deepseek-web-search"
    destination = scratch / f"task-7-owned-diagnostics-{uuid4().hex}.log"
    with destination.open("x", encoding="utf-8") as output:
        output.write(safe)
    print(f"sanitized test-owned diagnostics: {destination}")
    return destination


def _publish_browser_evidence(directory: Path, owner: str) -> None:
    marker = directory / "browser-artifact-root.txt"
    if marker.is_file():
        artifacts = Path(marker.read_text(encoding="utf-8")).resolve()
        expected = (Path.home() / ".codex" / "artifacts").resolve()
        if artifacts.parent != expected or not re.fullmatch(r"web-tools-[0-9a-f]{32}", artifacts.name) or artifacts.is_symlink():
            raise RuntimeError("invalid owned browser artifact destination")
        manifest = ROOT.parents[1] / ".superpowers/sdd/2026-11-07-deepseek-web-search" / f"task-7-browser-artifacts-{owner}.json"
        manifest.write_text(json.dumps({"artifactRoot": str(artifacts),
            "files": [str(path) for path in artifacts.rglob("*") if path.is_file()]}, indent=2), encoding="utf-8")
        print(f"browser artifact manifest: {manifest}")
    desktop = ROOT.parents[1] / "desktop"
    next_env_backup = directory / "next-env-before.bin"
    if next_env_backup.is_file():
        next_env = desktop / "next-env.d.ts"
        current = next_env.read_bytes()
        previous = next_env_backup.read_bytes()
        if current != previous:
            if f"e2e-web-tools-{owner}".encode() not in current:
                raise RuntimeError("generated Next file changed outside owned build")
            next_env.write_bytes(previous)
    dist = desktop / ".next" / f"e2e-web-tools-{owner}"
    if dist.exists():
        resolved = dist.resolve()
        if (not resolved.is_relative_to(desktop.resolve()) or resolved.parent != (desktop / ".next").resolve()
                or resolved.name != f"e2e-web-tools-{owner}" or dist.is_symlink()):
            raise RuntimeError("refusing to remove an unowned browser build directory")
        shutil.rmtree(resolved)
        print("test-owned browser build directory removed after Job zero")
    config = desktop / f"tsconfig.web-tools-{owner}.json"
    if config.exists():
        if config.is_symlink() or config.resolve().parent != desktop.resolve():
            raise RuntimeError("refusing to remove an unowned browser tsconfig")
        config.unlink()


def _run_in_owned_root(phase: str, base_env: dict[str, str], *, port: int | None, secret: str | None) -> int:
    base = Path(tempfile.gettempdir()).resolve()
    directory = Path(tempfile.mkdtemp(prefix="web-tool-acceptance-", dir=base)).resolve()
    owner = uuid4().hex
    marker = directory / ".web-tool-owner"
    marker.write_text(owner, encoding="utf-8")
    job_confirmed = False
    try:
        temporary = directory / "tmp"
        temporary.mkdir()
        (directory / "sitecustomize.py").write_text(_EGRESS_GUARD, encoding="utf-8")
        child = {**base_env, "PYTHONPATH": os.pathsep.join((str(directory), str(ROOT))),
                 "TEMP": str(temporary), "TMP": str(temporary),
                 "WEB_TEST_DIAGNOSTICS_FILE": str(directory / "owned-tails.log"),
                 "WEB_TEST_HERMETIC": "1", "WEB_TEST_ALLOWED_PORTS": "",
                 "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false",
                 "HF_HUB_OFFLINE": "1", "DO_NOT_TRACK": "1", "ANONYMIZED_TELEMETRY": "false"}
        if phase == "browser":
            from tests.support.agent_server_process import _reserve_loopback_port

            child["WEB_TEST_BROWSER_ORIGIN"] = f"http://127.0.0.1:{_reserve_loopback_port()}"
            child["WEB_TEST_BROWSER_RUN_ID"] = owner
        if phase not in {"isolation", "boundary"}:
            if port is None or secret is None:
                raise ValueError("test database is required")
            child["WEB_TEST_ALLOWED_PORTS"] = str(port)
            child["API_SERVER_TEST_ADMIN_URL"] = f"postgresql+psycopg://postgres:{secret}@127.0.0.1:{port}/postgres"
        code = _pytest_in_job(phase, directory, child)
        job_confirmed = True
        if phase == "isolation" and code == 0:
            job_confirmed = False
            code = _pytest_in_job(phase, directory, child, ownership=True)
            job_confirmed = True
        if phase not in {"isolation", "boundary"} or code:
            # Do not remove owned test artifacts until sanitized evidence has
            # been persisted successfully outside this temporary root.
            job_confirmed = False
            _publish_owned_diagnostics(directory, secret)
            job_confirmed = True
        if phase == "browser":
            job_confirmed = False
            _publish_browser_evidence(directory, owner)
            job_confirmed = True
        return code
    finally:
        if job_confirmed:
            if (directory.parent != base or not directory.name.startswith("web-tool-acceptance-")
                    or directory.is_symlink() or not marker.is_file()
                    or marker.read_text(encoding="utf-8") != owner):
                raise RuntimeError("refusing to remove an unowned test root")
            shutil.rmtree(directory)
        else:
            print(f"test-owned root retained because Job cleanup was not confirmed: {directory}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=tuple(PHASE_FILTERS), required=True)
    phase = parser.parse_args().phase
    base_env = _minimal_environment()
    if phase in {"isolation", "boundary"}:
        return _run_in_owned_root(phase, base_env, port=None, secret=None)
    with _owned_postgres(base_env) as (port, secret):
        return _run_in_owned_root(phase, base_env, port=port, secret=secret)


if __name__ == "__main__":
    raise SystemExit(main())
