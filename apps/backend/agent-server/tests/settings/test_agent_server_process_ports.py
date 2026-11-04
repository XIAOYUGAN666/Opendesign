from __future__ import annotations

import errno
import os
from types import SimpleNamespace

import pytest
from tests.support import agent_server_process as owner


@pytest.mark.skipif(os.name != "nt", reason="Windows TCP candidate allocation")
def test_fixture_port_avoids_dynamic_and_excluded_ranges_before_bind(
    monkeypatch,
):
    calls = []

    def run(args, **kwargs):
        calls.append(("netsh", args[4]))
        return SimpleNamespace(
            stdout=(
                "Start Port : 49152\nNumber of Ports : 16384\n"
                if args[4] == "dynamicportrange"
                else "Start Port    End Port\n----------    --------\n1024 1025 *\n"
            )
        )

    class Listener:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            calls.append(("close",))

        def setsockopt(self, level, option, value):
            calls.append(("option", level, option, value))

        def bind(self, address):
            self.port = address[1] or 49959
            calls.append(("bind", address))

        def getsockname(self):
            return "127.0.0.1", self.port

        def listen(self, backlog):
            calls.append(("listen", backlog))

    monkeypatch.setattr(owner.subprocess, "run", run)
    monkeypatch.setattr(owner.socket, "socket", lambda *_: Listener())
    monkeypatch.setattr(owner.secrets, "randbelow", lambda _: 0)

    assert owner._reserve_loopback_port() == 1026
    assert ("bind", ("127.0.0.1", 1026)) in calls
    assert ("listen", 1) in calls
    option = (
        "option",
        owner.socket.SOL_SOCKET,
        owner.socket.SO_EXCLUSIVEADDRUSE,
        1,
    )
    assert calls.index(option) < calls.index(("bind", ("127.0.0.1", 1026)))
    assert calls[-1] == ("close",)


@pytest.mark.skipif(os.name != "nt", reason="Windows TCP candidate allocation")
@pytest.mark.parametrize("error_number", [errno.EADDRINUSE, errno.EACCES])
def test_fixture_port_probes_a_different_candidate_after_an_occupied_or_denied_bind(
    monkeypatch, error_number
):
    probes = []
    monkeypatch.setattr(
        owner,
        "_windows_unavailable_tcp_ranges",
        lambda: ((1024, 1025), (1028, 65535)),
    )
    monkeypatch.setattr(owner.secrets, "randbelow", lambda _: 0)

    class Listener:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            probes.append("closed")

        def setsockopt(self, *_):
            pass

        def bind(self, address):
            self.port = address[1]
            probes.append(self.port)
            if self.port == 1026:
                raise OSError(
                    error_number, "synthetic occupied or unavailable candidate"
                )

        def listen(self, _):
            pass

        def getsockname(self):
            return "127.0.0.1", self.port

    monkeypatch.setattr(owner.socket, "socket", lambda *_: Listener())
    assert owner._reserve_loopback_port() == 1027
    assert probes == [1026, "closed", 1027, "closed"]


@pytest.mark.skipif(os.name != "nt", reason="Windows TCP candidate allocation")
def test_fixture_port_rejects_unparseable_windows_dynamic_configuration(
    monkeypatch,
):
    monkeypatch.setattr(
        owner.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(stdout="unexpected output"),
    )
    with pytest.raises(RuntimeError, match="dynamic TCP"):
        owner._reserve_loopback_port()


@pytest.mark.skipif(os.name != "nt", reason="Windows TCP candidate allocation")
def test_fixture_port_rejects_exhausted_candidate_space(monkeypatch):
    monkeypatch.setattr(
        owner, "_windows_unavailable_tcp_ranges", lambda: ((1024, 65535),)
    )
    with pytest.raises(RuntimeError, match="No eligible"):
        owner._reserve_loopback_port()


@pytest.mark.skipif(
    os.name != "nt", reason="Windows exclusive listener protection"
)
def test_fixture_port_does_not_steal_an_existing_reusable_listener(
    monkeypatch,
):
    port = owner._reserve_loopback_port()
    with owner.socket.socket(
        owner.socket.AF_INET, owner.socket.SOCK_STREAM
    ) as listener:
        listener.setsockopt(
            owner.socket.SOL_SOCKET, owner.socket.SO_REUSEADDR, 1
        )
        listener.bind(("127.0.0.1", port))
        listener.listen(1)
        monkeypatch.setattr(
            owner,
            "_windows_unavailable_tcp_ranges",
            lambda: ((1024, port - 1), (port + 1, 65535)),
        )
        with pytest.raises(RuntimeError, match="No bindable"):
            owner._reserve_loopback_port()
        assert listener.getsockname() == ("127.0.0.1", port)


def test_non_windows_fixture_retains_os_assigned_port_behavior(monkeypatch):
    bindings = []

    class Listener:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def bind(self, address):
            bindings.append(address)

        def getsockname(self):
            return "127.0.0.1", 23456

    monkeypatch.setattr(owner, "os", SimpleNamespace(name="posix"))
    monkeypatch.setattr(owner.socket, "socket", lambda *_: Listener())
    monkeypatch.setattr(
        owner,
        "_windows_unavailable_tcp_ranges",
        lambda: pytest.fail("Windows query on POSIX"),
    )
    assert owner._reserve_loopback_port() == 23456
    assert bindings == [("127.0.0.1", 0)]
