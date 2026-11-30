"""Compose one Agent-owned plugin runtime from durable and session state."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from .admission.run_scope import capture_run_scope
from .configuration.service import PreferenceService
from .configuration.package_settings import PackageSettings
from .install.commit import InstallCommitter
from .install.operations import PackageOperations
from .install.remove import reap_retired_files
from .marketplace import MarketIndex
from .mcp.installed import connect_installed_server, resolve_servers as package_servers
from .mcp.oauth_sessions import OAuthSessions
from .mcp.session_pool import ThreadSessionPool
from .mcp.session_pool import ServerBinding
from .store.installed import InstalledStore
from .store.layout import PluginLayout


class PluginRuntime:
    def __init__(self, state_dir: Path, connect=None, resolve_servers=None):
        self.layout = PluginLayout(state_dir)
        self.market = MarketIndex(self.layout.root / "market-history.json")
        self.installed = InstalledStore(self.layout)
        self.preferences = PreferenceService(self.layout.root / "config.toml")
        self.package_settings = PackageSettings()
        self.installations = InstallCommitter(self.installed, self.preferences)
        self.operations = PackageOperations(self)
        self.sessions = ThreadSessionPool(connect or self._connect)
        self.oauth = OAuthSessions()
        self.resolve_servers = resolve_servers or self._resolve_servers
        self._refresh_task: asyncio.Task | None = None
        self._reaper: asyncio.Task | None = None

    def start(self) -> None:
        def files_in_use(plugin_id: str) -> bool:
            return any(
                binding.plugin_id == plugin_id
                for binding in self.sessions.retiring.copy().values()
            )

        async def reap_idle():
            while True:
                await asyncio.to_thread(reap_retired_files, self.layout, files_in_use)
                await asyncio.sleep(5)
                self.sessions.reap()

        self._reaper = asyncio.create_task(reap_idle())

    def _resolve_servers(self, packages, preferences, _thread_id):
        return tuple(package_servers(self.layout, packages, preferences))

    @asynccontextmanager
    async def _connect(self, binding):
        packages = await asyncio.to_thread(self.installed.available_packages)
        package = next((item for item in packages
                        if item.installation_id == binding.installation_id and item.release.version == binding.version), None)
        if package is None or package.release.package_id in self.operations.uninstalling:
            raise ValueError("installationUnavailable")
        async with connect_installed_server(self.layout, package, binding, self.oauth, self.package_settings) as tools:
            yield tools

    async def subscribe_thread(self, thread_id: str, subscription_id: str) -> None:
        self.sessions.subscribe_thread(thread_id, subscription_id)
        if self.resolve_servers is not None:
            await self.refresh_thread(thread_id)

    async def refresh_thread(self, thread_id: str) -> None:
        bindings: tuple[ServerBinding, ...] = await asyncio.to_thread(self._bindings, thread_id)
        await self.sessions.prepare(thread_id, bindings)

    def _bindings(self, thread_id):
        return tuple(self.resolve_servers(self._available_packages(), self.preferences.read(), thread_id))

    def _available_packages(self):
        return tuple(
            package for package in self.installed.available_packages()
            if package.release.package_id not in self.operations.uninstalling
        )

    def refresh_loaded_threads(self) -> None:
        if self._refresh_task is not None:
            self._refresh_task.cancel()

        async def refresh():
            for thread_id in tuple(self.sessions.threads):
                await self.refresh_thread(thread_id)

        self._refresh_task = asyncio.create_task(refresh())

    def unsubscribe_thread(self, thread_id: str, subscription_id: str) -> None:
        self.sessions.unsubscribe_thread(thread_id, subscription_id)

    def clear_installation_authorization(self, installation_id: str) -> None:
        from .package.installed import installed_metadata

        for package in self.installed.packages():
            if package.installation_id != installation_id:
                continue
            metadata = installed_metadata(self.layout, package)
            declarations = (((installation_id, name, server["url"]), server)
                            for name, server in metadata.servers.items() if server["type"] == "streamable-http")
            self.oauth.clear(installation_id, declarations)

    async def admit(
        self, thread_id: str, references: tuple[str, ...] = (), *,
        connector_limit: frozenset[str] | None = None,
    ):
        preferences = self.preferences.read()
        packages = await asyncio.to_thread(self._available_packages)
        bindings = await asyncio.to_thread(lambda: tuple(self.resolve_servers(packages, preferences, thread_id)))
        bindings = await self.sessions.prepare(thread_id, bindings, connector_limit=connector_limit)
        return await capture_run_scope(
            self.sessions, thread_id, preferences.version, references, preferences.values,
            allowed=frozenset(bindings), packages=packages,
        )

    async def close(self) -> None:
        await self.operations.close()
        background = [task for task in (self._refresh_task, self._reaper) if task is not None]
        for task in background:
            task.cancel()
        await asyncio.gather(*background, return_exceptions=True)
        await self.oauth.close()
        await self.sessions.close()
        await asyncio.to_thread(reap_retired_files, self.layout)
