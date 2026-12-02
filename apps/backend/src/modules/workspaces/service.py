from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import Select, and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.common.exceptions import (
    WorkspaceArchived,
    WorkspaceBindingChanged,
    WorkspaceIntentConsumed,
    WorkspaceIntentExpired,
    WorkspaceKindMismatch,
    WorkspaceNotFound,
    WorkspaceRootAlreadyBound,
    WorkspaceUnavailable,
)
from src.modules.workspaces.enums import WorkspaceBindingStatus, WorkspaceKind, WorkspaceStatus
from src.modules.workspaces.filesystem.path_policy import WorkspacePathPolicy
from src.modules.workspaces.models import Workspace, WorkspaceBinding, WorkspaceFolderIntent
from src.modules.workspaces.schemas import (
    RuntimeBindingView,
    WorkspaceBindingView,
    WorkspaceCreate,
    WorkspaceDisplayView,
    WorkspaceFolderIntentSummary,
    WorkspacePatch,
    WorkspaceRelink,
    WorkspaceView,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def is_workspace_intent_expired(expires_at: datetime, now: datetime) -> bool:
    return expires_at <= now


def _workspace_directory_is_available(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


class WorkspaceService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        data_dir: Path,
        path_policy: WorkspacePathPolicy | None = None,
        workspace_intent_ttl: timedelta = timedelta(seconds=300),
        now: Callable[[], datetime] = _utc_now,
        workspace_availability_probe: Callable[[Path], bool] = _workspace_directory_is_available,
    ) -> None:
        self._session_factory = session_factory
        self._data_dir = data_dir
        self._path_policy = path_policy or WorkspacePathPolicy()
        self._workspace_intent_ttl = workspace_intent_ttl
        self._now = now
        self._workspace_availability_probe = workspace_availability_probe

    async def create_managed(self, request: WorkspaceCreate) -> WorkspaceView:
        workspace_id = uuid4()
        binding_id = uuid4()
        root = self._path_policy.allocate_managed_root(self._data_dir, workspace_id)
        root.private_path.mkdir(parents=True, exist_ok=False)
        try:
            async with self._session_factory() as session, session.begin():
                workspace = Workspace(
                    id=workspace_id,
                    name=request.name or "",
                    kind=request.kind,
                    primary_workspace_binding_id=binding_id,
                )
                binding = WorkspaceBinding(
                    id=binding_id,
                    workspace_id=workspace_id,
                    kind=request.kind,
                    canonical_root_private=str(root.private_path),
                    canonical_root_key_private=root.private_key,
                    display_name=root.display_name,
                    binding_version=1,
                )
                session.add_all((workspace, binding))
                await session.flush()
                response = self._to_view(workspace, binding)
            return response
        except Exception:
            root.private_path.rmdir()
            root.private_path.parent.rmdir()
            raise

    async def create_workspace_intent(self, selected_path: str) -> WorkspaceFolderIntentSummary:
        root = self._path_policy.canonicalize_selected_directory(selected_path)
        now = self._now()
        intent = WorkspaceFolderIntent(
            id=uuid4(),
            canonical_root_private=str(root.private_path),
            canonical_root_key_private=root.private_key,
            display_name=root.display_name,
            expires_at=now + self._workspace_intent_ttl,
        )
        async with self._session_factory() as session, session.begin():
            session.add(intent)
            await session.flush()
            return WorkspaceFolderIntentSummary(
                id=intent.id,
                display_name=intent.display_name,
                display_path=root.display_path,
                expires_at=intent.expires_at,
            )

    async def create_linked(self, request: WorkspaceCreate) -> WorkspaceView:
        workspace_intent_id = request.workspace_intent_id
        if workspace_intent_id is None:
            raise ValueError("linked workspaces require a workspace intent")

        canonical_root_key: str | None = None
        try:
            async with self._session_factory() as session, session.begin():
                intent = await session.scalar(
                    select(WorkspaceFolderIntent)
                    .where(WorkspaceFolderIntent.id == workspace_intent_id)
                    .with_for_update()
                )
                if intent is None or is_workspace_intent_expired(intent.expires_at, self._now()):
                    raise WorkspaceIntentExpired()
                if intent.consumed_at is not None:
                    raise WorkspaceIntentConsumed()

                canonical_root_key = intent.canonical_root_key_private
                existing_workspace_id = await self._current_workspace_for_root(
                    session, canonical_root_key
                )
                if existing_workspace_id is not None:
                    raise WorkspaceRootAlreadyBound(existing_workspace_id)

                workspace = Workspace(
                    id=uuid4(),
                    name=request.name or intent.display_name,
                    kind=request.kind,
                    primary_workspace_binding_id=uuid4(),
                )
                binding = WorkspaceBinding(
                    id=workspace.primary_workspace_binding_id,
                    workspace_id=workspace.id,
                    kind=request.kind,
                    canonical_root_private=intent.canonical_root_private,
                    canonical_root_key_private=canonical_root_key,
                    display_name=intent.display_name,
                    binding_version=1,
                )
                intent.consumed_at = self._now()
                session.add_all((workspace, binding))
                await session.flush()
                return self._to_view(workspace, binding)
        except IntegrityError as error:
            if self._constraint_name(error) != "workspace_bindings_one_current_root_unique":
                raise
            if canonical_root_key is None:
                raise
            existing_workspace_id = await self._current_workspace_for_root_in_new_session(
                canonical_root_key
            )
            if existing_workspace_id is None:
                raise
            raise WorkspaceRootAlreadyBound(existing_workspace_id) from error

    async def relink(self, workspace_id: UUID, request: WorkspaceRelink) -> WorkspaceView:
        canonical_root_key: str | None = None
        try:
            async with self._session_factory() as session, session.begin():
                workspace = await session.scalar(
                    select(Workspace).where(Workspace.id == workspace_id).with_for_update()
                )
                if workspace is None:
                    raise WorkspaceNotFound()
                if workspace.status == WorkspaceStatus.ARCHIVED:
                    raise WorkspaceArchived(workspace.id)

                old_binding = await session.scalar(
                    select(WorkspaceBinding)
                    .where(
                        WorkspaceBinding.id == workspace.primary_workspace_binding_id,
                        WorkspaceBinding.workspace_id == workspace.id,
                    )
                    .with_for_update()
                )
                if old_binding is None:
                    raise WorkspaceNotFound()

                managed_recovery = (
                    workspace.kind == WorkspaceKind.MANAGED
                    and workspace.status == WorkspaceStatus.UNAVAILABLE
                    and old_binding.status
                    in {
                        WorkspaceBindingStatus.MISSING,
                        WorkspaceBindingStatus.UNAVAILABLE,
                        WorkspaceBindingStatus.CHANGED,
                    }
                )
                if workspace.kind != WorkspaceKind.LINKED and not managed_recovery:
                    raise WorkspaceKindMismatch(workspace.id)

                intent = await session.scalar(
                    select(WorkspaceFolderIntent)
                    .where(WorkspaceFolderIntent.id == request.workspace_intent_id)
                    .with_for_update()
                )
                if intent is None or is_workspace_intent_expired(intent.expires_at, self._now()):
                    raise WorkspaceIntentExpired()
                if intent.consumed_at is not None:
                    raise WorkspaceIntentConsumed()

                canonical_root_key = intent.canonical_root_key_private
                existing_workspace_id = await self._current_workspace_for_root(
                    session, canonical_root_key
                )
                if existing_workspace_id is not None:
                    raise WorkspaceRootAlreadyBound(existing_workspace_id)

                old_binding.status = WorkspaceBindingStatus.REVOKED
                await session.flush()
                binding = WorkspaceBinding(
                    id=uuid4(),
                    workspace_id=workspace.id,
                    kind=WorkspaceKind.LINKED,
                    canonical_root_private=intent.canonical_root_private,
                    canonical_root_key_private=canonical_root_key,
                    display_name=intent.display_name,
                    binding_version=old_binding.binding_version + 1,
                )
                if managed_recovery:
                    workspace.kind = WorkspaceKind.LINKED
                workspace.primary_workspace_binding_id = binding.id
                workspace.status = WorkspaceStatus.ACTIVE
                intent.consumed_at = self._now()
                session.add(binding)
                await session.flush()
                await session.refresh(workspace)
                return self._to_view(workspace, binding)
        except IntegrityError as error:
            if self._constraint_name(error) != "workspace_bindings_one_current_root_unique":
                raise
            if canonical_root_key is None:
                raise
            existing_workspace_id = await self._current_workspace_for_root_in_new_session(
                canonical_root_key
            )
            if existing_workspace_id is None:
                raise
            raise WorkspaceRootAlreadyBound(existing_workspace_id) from error

    async def list(
        self, include_archived: bool = False, include_unlisted: bool = False
    ) -> list[WorkspaceView]:
        statement = self._workspace_binding_statement().order_by(
            Workspace.sort_order, Workspace.created_at
        )
        if not include_archived:
            statement = statement.where(Workspace.status != WorkspaceStatus.ARCHIVED)
        if not include_unlisted:
            statement = statement.where(Workspace.is_listed.is_(True))

        async with self._session_factory() as session:
            result = await session.execute(statement)
            return [self._to_view(workspace, binding) for workspace, binding in result.tuples()]

    async def get(self, workspace_id: UUID) -> WorkspaceView:
        return await self.refresh_availability(workspace_id)

    async def display(self, workspace_id: UUID) -> WorkspaceDisplayView:
        async with self._session_factory() as session:
            workspace, binding = await self._get_workspace_and_binding(session, workspace_id)
            return WorkspaceDisplayView(
                workspace_id=workspace.id,
                workspace_binding_version=binding.binding_version,
                display_path=binding.canonical_root_private,
            )

    async def refresh_availability(self, workspace_id: UUID) -> WorkspaceView:
        """Refresh only the current root's directory metadata for a selected Workspace."""
        async with self._session_factory() as session:
            async with session.begin():
                workspace, binding = await self._get_workspace_and_binding(session, workspace_id)
                if workspace.status == WorkspaceStatus.ARCHIVED:
                    return self._to_view(workspace, binding)

                root_is_available = self._workspace_availability_probe(
                    Path(binding.canonical_root_private)
                )
                workspace.status = (
                    WorkspaceStatus.ACTIVE if root_is_available else WorkspaceStatus.UNAVAILABLE
                )
                binding.status = (
                    WorkspaceBindingStatus.ACTIVE
                    if root_is_available
                    else WorkspaceBindingStatus.MISSING
                )
                await session.flush()
                await session.refresh(workspace)
                response = self._to_view(workspace, binding)
            return response

    async def get_runtime_binding(
        self,
        workspace_id: UUID,
        binding_version: int,
    ) -> RuntimeBindingView:
        async with self._session_factory() as session, session.begin():
            workspace, binding = await self._get_workspace_and_binding(session, workspace_id)
            if workspace.status == WorkspaceStatus.ARCHIVED:
                raise WorkspaceArchived(workspace.id)

            root_is_available = self._workspace_availability_probe(
                Path(binding.canonical_root_private)
            )
            workspace.status = (
                WorkspaceStatus.ACTIVE if root_is_available else WorkspaceStatus.UNAVAILABLE
            )
            binding.status = (
                WorkspaceBindingStatus.ACTIVE
                if root_is_available
                else WorkspaceBindingStatus.MISSING
            )
            await session.flush()
            await session.refresh(workspace)
            current_version = binding.binding_version
            current_status = workspace.status
            current_binding_status = binding.status

        if binding_version != current_version:
            raise WorkspaceBindingChanged()
        if (
            current_status != WorkspaceStatus.ACTIVE
            or current_binding_status != WorkspaceBindingStatus.ACTIVE
        ):
            raise WorkspaceUnavailable(workspace_id)
        return RuntimeBindingView(
            workspace_id=workspace_id,
            workspace_binding_version=current_version,
            workspace_status=WorkspaceStatus.ACTIVE,
            binding_availability="available",
        )


    async def patch(self, workspace_id: UUID, request: WorkspacePatch) -> WorkspaceView:
        async with self._session_factory() as session, session.begin():
            workspace, binding = await self._get_workspace_and_binding(session, workspace_id)
            if workspace.status == WorkspaceStatus.ARCHIVED:
                if request.archive is True:
                    return self._to_view(workspace, binding)
                raise WorkspaceArchived(workspace.id)

            if request.archive is True:
                workspace.status = WorkspaceStatus.ARCHIVED
            if request.name is not None:
                workspace.name = request.name
            if request.is_listed is not None:
                workspace.is_listed = request.is_listed
            if request.sort_order is not None:
                workspace.sort_order = request.sort_order

            await session.flush()
            await session.refresh(workspace)
            return self._to_view(workspace, binding)

    @staticmethod
    def _workspace_binding_statement() -> Select[tuple[Workspace, WorkspaceBinding]]:
        return select(Workspace, WorkspaceBinding).join(
            WorkspaceBinding,
            and_(
                WorkspaceBinding.id == Workspace.primary_workspace_binding_id,
                WorkspaceBinding.workspace_id == Workspace.id,
            ),
        )

    async def _get_workspace_and_binding(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        *,
        for_update: bool = False,
    ) -> tuple[Workspace, WorkspaceBinding]:
        statement = self._workspace_binding_statement().where(Workspace.id == workspace_id)
        if for_update:
            statement = statement.with_for_update()
        result = await session.execute(statement)
        row = result.tuples().one_or_none()
        if row is None:
            raise WorkspaceNotFound()
        return row[0], row[1]





















    async def _current_workspace_for_root(
        self,
        session: AsyncSession,
        canonical_root_key: str,
    ) -> UUID | None:
        workspace_id = await session.scalar(
            select(WorkspaceBinding.workspace_id)
            .where(
                WorkspaceBinding.canonical_root_key_private == canonical_root_key,
                WorkspaceBinding.status != WorkspaceBindingStatus.REVOKED,
            )
            .limit(1)
        )
        return workspace_id if isinstance(workspace_id, UUID) else None










    async def _current_workspace_for_root_in_new_session(
        self,
        canonical_root_key: str,
    ) -> UUID | None:
        async with self._session_factory() as session:
            return await self._current_workspace_for_root(session, canonical_root_key)

    @staticmethod
    def _constraint_name(error: IntegrityError) -> str | None:
        diagnostics = getattr(error.orig, "diag", None)
        constraint_name = getattr(diagnostics, "constraint_name", None)
        return constraint_name if isinstance(constraint_name, str) else None

    @staticmethod
    def _to_view(
        workspace: Workspace,
        binding: WorkspaceBinding,
    ) -> WorkspaceView:
        return WorkspaceView(
            id=workspace.id,
            is_listed=workspace.is_listed if workspace.is_listed is not None else True,
            system_key=workspace.system_key,
            name=workspace.name,
            kind=workspace.kind,
            status=workspace.status,
            sort_order=workspace.sort_order,
            primary_workspace=WorkspaceBindingView(
                id=binding.id,
                kind=binding.kind,
                display_name=binding.display_name,
                display_path=f"…/{binding.display_name}",
                status=binding.status,
                binding_version=binding.binding_version,
                last_validated_at=binding.last_validated_at,
            ),
            created_at=workspace.created_at,
            updated_at=workspace.updated_at,
        )
