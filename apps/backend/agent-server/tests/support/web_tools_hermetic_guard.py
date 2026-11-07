"""Fixed pre-import isolation guard for web acceptance tests."""

from __future__ import annotations

import os
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


_PLATFORM_ENV = (
    "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP",
    "USERPROFILE", "APPDATA", "LOCALAPPDATA",
    "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432",
)


_EGRESS_GUARD = r'''
import asyncio
import builtins
import io
import os
import pathlib
import socket
import threading
os.environ['WEB_TEST_GUARD_LOADED'] = '1'
def forbid_dotenv(file):
    if isinstance(file, (str, bytes, os.PathLike)):
        name = os.path.basename(os.fsdecode(file)).lower()
        if name == '.env' or name.startswith('.env.'):
            raise PermissionError('test fixture dotenv blocked')
original_open = builtins.open
original_io_open = io.open
original_path_open = pathlib.Path.open
def checked_open(file, *args, **kwargs):
    forbid_dotenv(file)
    return original_open(file, *args, **kwargs)
def checked_io_open(file, *args, **kwargs):
    forbid_dotenv(file)
    return original_io_open(file, *args, **kwargs)
def checked_path_open(path, *args, **kwargs):
    forbid_dotenv(path)
    return original_path_open(path, *args, **kwargs)
builtins.open = checked_open
io.open = checked_io_open
pathlib.Path.open = checked_path_open
def ports():
    return {int(port) for port in os.environ.get('WEB_TEST_ALLOWED_PORTS', '').split(',') if port}
original_connect = socket.socket.connect
original_connect_ex = socket.socket.connect_ex
original_getaddrinfo = socket.getaddrinfo
original_socketpair = socket.socketpair
original_listen = socket.socket.listen
socketpair_scope = threading.local()
def socketpair(*args, **kwargs):
    socketpair_scope.active = True
    socketpair_scope.endpoint = None
    try:
        return original_socketpair(*args, **kwargs)
    finally:
        socketpair_scope.active = False
        socketpair_scope.endpoint = None
def listen(sock, *args, **kwargs):
    result = original_listen(sock, *args, **kwargs)
    if getattr(socketpair_scope, 'active', False):
        address = sock.getsockname()
        if isinstance(address, tuple) and address[0] == '127.0.0.1':
            socketpair_scope.endpoint = address[:2]
    return result
def permitted(address):
    return (isinstance(address, tuple) and len(address) >= 2
            and address[0] == '127.0.0.1' and address[1] in ports())
def connect(sock, address):
    if getattr(socketpair_scope, 'active', False) and address == getattr(socketpair_scope, 'endpoint', None):
        socketpair_scope.endpoint = None
        return original_connect(sock, address)
    if not permitted(address):
        raise PermissionError('test fixture egress blocked')
    return original_connect(sock, address)
def connect_ex(sock, address):
    if not permitted(address):
        raise PermissionError('test fixture egress blocked')
    return original_connect_ex(sock, address)
def getaddrinfo(host, port, *args, **kwargs):
    if host != '127.0.0.1' or not isinstance(port, int) or port not in ports():
        raise PermissionError('test fixture name resolution blocked')
    return original_getaddrinfo(host, port, *args, **kwargs)
socket.socket.connect = connect
socket.socket.connect_ex = connect_ex
socket.socket.listen = listen
socket.getaddrinfo = getaddrinfo
socket.socketpair = socketpair
original_async_connect = asyncio.BaseEventLoop.create_connection
async def async_connect(loop, protocol_factory, host=None, port=None, *args, **kwargs):
    if host != '127.0.0.1' or not isinstance(port, int) or port not in ports() or kwargs.get('sock') is not None:
        raise PermissionError('test fixture async egress blocked')
    return await original_async_connect(loop, protocol_factory, host, port, *args, **kwargs)
asyncio.BaseEventLoop.create_connection = async_connect
'''


def _minimal_environment() -> dict[str, str]:
    return {**{name: os.environ[name] for name in _PLATFORM_ENV if name in os.environ},
            "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
            "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}


def _guarded_child_environment(environment: dict[str, str]) -> dict[str, str]:
    environment = dict(environment)
    environment.pop("WEB_TEST_DIAGNOSTICS_FILE", None)
    ports: set[int] = set()
    if "PHASE0_INTERNAL_TOKEN" in environment:
        names = ("AGENT_SERVER_URL", "API_SERVER_URL")
        remove = ("DATABASE_URL", "API_SERVER_TEST_ADMIN_URL", "PHASE3_TEST_ADMIN_URL", "PHASE3_TEST_DATABASE_URL")
    elif "PHASE3_API_PORT" in environment:
        names = ("DATABASE_URL",)
        ports.add(int(environment["PHASE3_API_PORT"]))
        remove = ("API_SERVER_TEST_ADMIN_URL", "PHASE3_TEST_ADMIN_URL", "PHASE3_TEST_DATABASE_URL")
    else:
        names = ("PHASE3_TEST_ADMIN_URL", "PHASE3_TEST_DATABASE_URL")
        remove = ()
    for name in names:
        value = environment.get(name)
        if value:
            parsed = urlsplit(value)
            if parsed.hostname != "127.0.0.1" or parsed.port is None:
                raise ValueError("test service address must be loopback with an explicit port")
            ports.add(parsed.port)
    for name in remove:
        environment.pop(name, None)
    environment["WEB_TEST_ALLOWED_PORTS"] = ",".join(str(port) for port in sorted(ports))
    return environment


def _adapt_api_launch(args, kwargs, *, api_root: Path, role_cwd: Path):
    """Replace only the stack helper's fixed uv Python invocation in this fixture."""
    argv = list(args)
    if (len(argv) != 7 or Path(argv[0]).stem.lower() != "uv"
            or argv[1:4] != ["run", "--project", str(api_root)]
            or argv[4:6] != ["python", "-c"]):
        raise ValueError("unexpected test API command")
    interpreter = api_root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    code = argv[6].replace('Config("alembic.ini")', f"Config({str(api_root / 'alembic.ini')!r})")
    adapted = dict(kwargs)
    environment = dict(adapted["env"])
    guard_path = environment.get("PYTHONPATH")
    if not guard_path:
        raise ValueError("test API pre-import guard unavailable")
    environment["PYTHONPATH"] = os.pathsep.join((guard_path, str(api_root)))
    adapted["env"] = environment
    adapted["cwd"] = role_cwd
    return [str(interpreter), "-c", code], adapted


_OWNED_SECRETS: set[str] = set()
_OWNED_LOG_FILES = {
    "Agent startup": "owned-agent-startup.log",
    "API startup": "owned-api-startup.log",
    "API database helper failure": "owned-api-helper-failure.log",
    "API database helper timeout": "owned-api-helper-timeout.log",
    "API database helper timeout stdout": "owned-api-helper-timeout-stdout.log",
    "API database helper timeout stderr": "owned-api-helper-timeout-stderr.log",
    "Browser process": "owned-browser-process.log",
    "Model construction and invocation evidence": "owned-model-evidence.log",
    "Web transport evidence": "owned-web-transport.log",
}
_CREDENTIAL_NAMES = frozenset({
    "API_SERVER_AGENT_TOKEN", "API_SERVER_PUBLIC_TOKEN", "API_SERVER_TAURI_TOKEN",
    "AGENT_SERVER_RUNTIME_TOKEN", "AGENT_SERVER_UI_TOKEN", "AGENT_SERVER_CONTROL_TOKEN",
    "PHASE0_INTERNAL_TOKEN", "PHASE0_UI_TOKEN", "PHASE0_CONTROL_TOKEN",
    "DEEPSEEK_API_KEY", "DEEPSEEK_SEARCH_API_KEY", "OPENAI_API_KEY", "E2B_API_KEY",
    "POSTGRES_PASSWORD", "PHASE3_TEST_OWNER",
})


def _remember_owned_secrets(environment: dict[str, str]) -> None:
    for key in _CREDENTIAL_NAMES:
        value = environment.get(key)
        if value and len(value) >= 4:
            _OWNED_SECRETS.add(value)
    for key in ("DATABASE_URL", "API_SERVER_TEST_ADMIN_URL", "PHASE3_TEST_ADMIN_URL", "PHASE3_TEST_DATABASE_URL"):
        value = environment.get(key)
        if value:
            password = urlsplit(value).password
            if password and len(password) >= 4:
                _OWNED_SECRETS.add(unquote(password))


def _redact_owned_output(text: str, *, secrets: set[str], private_prefixes: tuple[str, ...]) -> str:
    """Bound and redact output produced solely by this test-owned stack."""
    for value in sorted((v for v in secrets if len(v) >= 4), key=len, reverse=True):
        text = text.replace(value, "[TEST-CREDENTIAL]")
    text = re.sub(r"(?i)\b(?:https?|postgres(?:ql)?(?:\+[a-z0-9]+)?)://[^\s\"'<>]+", "[URL]", text)
    for prefix in sorted((p for p in private_prefixes if p), key=len, reverse=True):
        for variant in {prefix, prefix.replace("\\", "/"), prefix.replace("\\", "\\\\")}:
            text = re.sub(re.escape(variant), "[PRIVATE-PATH]", text, flags=re.IGNORECASE)
    text = re.sub(r"(?i)\b[a-z]:[\\/]+[^\s\"'<>]+", "[PRIVATE-PATH]", text)
    text = re.sub(r"(?<!\w)/(?:home|users|tmp|workspace)/[^\s\"'<>]+", "[PRIVATE-PATH]", text, flags=re.IGNORECASE)
    return text[-65536:]


def _exception_metadata(error: BaseException) -> list[dict]:
    """Return exception classes and repository-relative frame positions only."""
    repo = Path(__file__).resolve().parents[5]
    allowed = {"RuntimeError", "ValueError", "TimeoutError", "PermissionError", "AssertionError", "OSError", "ImportError", "NameError"}
    result = []
    seen = set()
    while error is not None and id(error) not in seen and len(result) < 8:
        seen.add(id(error))
        name = type(error).__name__
        frames = []
        trace = error.__traceback__
        while trace is not None:
            path = Path(trace.tb_frame.f_code.co_filename).resolve()
            if path.is_relative_to(repo) and ".venv" not in path.parts:
                function = trace.tb_frame.f_code.co_name
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", function):
                    frames.append({"file": path.relative_to(repo).as_posix(), "line": trace.tb_lineno, "function": function})
            trace = trace.tb_next
        result.append({"type": name if name in allowed else "OtherError", "category": "unknown", "frames": frames})
        error = error.__cause__ or error.__context__
    return result


def _log_metadata(path: Path) -> list[dict]:
    allowed = {"RuntimeError", "ValueError", "TimeoutError", "PermissionError", "AssertionError", "OSError", "ImportError", "NameError"}
    text = path.read_text(encoding="utf-8", errors="replace")[-65536:]
    names = re.findall(r"(?m)^([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)):", text)
    return [{"type": name if name in allowed else "OtherError", "category": "unknown"} for name in names[-20:]]
