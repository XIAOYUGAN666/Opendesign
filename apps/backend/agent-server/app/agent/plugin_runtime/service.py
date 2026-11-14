"""Compose one Agent-owned plugin runtime from durable and session state."""

from pathlib import Path

from .admission.run_scope import capture_run_scope
from .configuration.service import PreferenceService
from .install.commit import InstallCommitter
from .marketplace import MarketIndex
from .mcp.session_pool import ThreadSessionPool
from .mcp.session_pool import ServerBinding
from .store.installed import InstalledStore
from .store.layout import PluginLayout


class PluginRuntime:
    def __init__(self, state_dir: Path, connect, resolve_servers=None):
        self.layout = PluginLayout(state_dir)
        self.market = MarketIndex(self.layout.root / "market-history.json")
        self.installed = InstalledStore(self.layout)
        self.preferences = PreferenceService(self.layout.root / "config.toml")
        self.installations = InstallCommitter(self.installed, self.preferences)
        self.sessions = ThreadSessionPool(connect)
        self.authorizations = {}
        self.resolve_servers = resolve_servers

    async def subscribe_thread(self, thread_id: str, subscription_id: str) -> None:
        self.sessions.subscribe_thread(thread_id, subscription_id)
        if self.resolve_servers is not None:
            await self.refresh_thread(thread_id)

    async def refresh_thread(self, thread_id: str) -> None:
        bindings: tuple[ServerBinding, ...] = self.resolve_servers(
            self.installed.available_packages(), self.preferences.read(), thread_id
        )
        await self.sessions.prepare(thread_id, bindings)

    def unsubscribe_thread(self, thread_id: str, subscription_id: str) -> None:
        self.sessions.unsubscribe_thread(thread_id, subscription_id)

    def clear_installation_authorization(self, installation_id: str) -> None:
        for storage in self.authorizations.get(installation_id, ()):
            storage.clear()
        self.authorizations.pop(installation_id, None)

    async def admit(self, thread_id: str, references: tuple[str, ...] = ()):
        return await capture_run_scope(
            self.sessions, thread_id, self.preferences.read().version, references
        )

    async def close(self) -> None:
        await self.sessions.close()
