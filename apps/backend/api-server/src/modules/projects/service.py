from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import Select, and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.common.exceptions import (
    ProjectArchived,
    ProjectKindMismatch,
    ProjectNotFound,
    ProjectUnavailable,
    WorkspaceBindingChanged,
    WorkspaceIntentConsumed,
    WorkspaceIntentExpired,
    WorkspaceRootAlreadyBound,
)
from src.modules.projects.enums import ProjectKind, ProjectStatus, WorkspaceBindingStatus
from src.modules.projects.models import Project, WorkspaceBinding, WorkspaceFolderIntent
from src.modules.projects.schemas import (
    ProjectCreate,
    ProjectPatch,
    ProjectRelink,
    ProjectView,
    RuntimeBindingView,
    WorkspaceBindingView,
    WorkspaceFolderIntentSummary,
)
from src.modules.projects.workspace.path_policy import WorkspacePathPolicy


def _utc_now() -> datetime:
    return datetime.now(UTC)


def is_workspace_intent_expired(expires_at: datetime, now: datetime) -> bool:
    return expires_at <= now


def _workspace_directory_is_available(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


def system_project_display_name(
    project_name: str,
    system_key: str | None,
    ordinary_project_names: set[str],
) -> str:
    if system_key == "legacy-default" and project_name in ordinary_project_names:
        return f"{project_name}（默认）"
    return project_name


class ProjectService:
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

    async def create_managed(self, request: ProjectCreate) -> ProjectView:
        project_id = uuid4()
        binding_id = uuid4()
        root = self._path_policy.allocate_managed_root(self._data_dir, project_id)
        root.private_path.mkdir(parents=True, exist_ok=False)
        try:
            async with self._session_factory() as session, session.begin():
                project = Project(
                    id=project_id,
                    name=request.name or "",
                    kind=request.kind,
                    primary_workspace_binding_id=binding_id,
                )
                binding = WorkspaceBinding(
                    id=binding_id,
                    project_id=project_id,
                    kind=request.kind,
                    canonical_root_private=str(root.private_path),
                    canonical_root_key_private=root.private_key,
                    display_name=root.display_name,
                    binding_version=1,
                )
                session.add_all((project, binding))
                await session.flush()
                response = self._to_view(project, binding)
            return response
        except Exception:
            root.private_path.rmdir()
            root.private_path.parent.rmdir()
            raise

    async def ensure_system_project(
        self,
        *,
        system_key: str,
        display_name: str,
        workspace_kind: ProjectKind,
    ) -> ProjectView:
        if not system_key or workspace_kind != ProjectKind.MANAGED:
            raise ValueError("system projects must use a managed workspace")

        project_id = uuid4()
        binding_id = uuid4()
        root = self._path_policy.allocate_managed_root(self._data_dir, project_id)
        root.private_path.mkdir(parents=True, exist_ok=False)
        keep_root = False

        try:
            async with self._session_factory() as session, session.begin():
                project = await session.scalar(
                    select(Project).where(Project.system_key == system_key).with_for_update()
                )
                if project is None:
                    project = Project(
                        id=project_id,
                        system_key=system_key,
                        name=display_name,
                        kind=workspace_kind,
                        primary_workspace_binding_id=binding_id,
                    )
                    binding = WorkspaceBinding(
                        id=binding_id,
                        project_id=project_id,
                        kind=workspace_kind,
                        canonical_root_private=str(root.private_path),
                        canonical_root_key_private=root.private_key,
                        display_name=root.display_name,
                        binding_version=1,
                    )
                    session.add_all((project, binding))
                    await session.flush()
                    keep_root = True
                else:
                    existing_binding = await session.scalar(
                        select(WorkspaceBinding)
                        .where(
                            WorkspaceBinding.id == project.primary_workspace_binding_id,
                            WorkspaceBinding.project_id == project.id,
                        )
                        .with_for_update()
                    )
                    if existing_binding is None:
                        raise ProjectNotFound()
                    binding = existing_binding

                ordinary_names = await self._ordinary_project_names(session)
                return self._to_view(
                    project,
                    binding,
                    name=system_project_display_name(
                        project.name, project.system_key, ordinary_names
                    ),
                )
        except IntegrityError:
            existing = await self._find_system_project(system_key)
            if existing is not None:
                return existing
            raise
        finally:
            if not keep_root and root.private_path.exists():
                root.private_path.rmdir()
                if root.private_path.parent.exists():
                    root.private_path.parent.rmdir()

    async def _find_system_project(self, system_key: str) -> ProjectView | None:
        async with self._session_factory() as session:
            result = await session.execute(
                self._project_binding_statement().where(Project.system_key == system_key)
            )
            row = result.tuples().one_or_none()
            if row is None:
                return None
            ordinary_names = await self._ordinary_project_names(session)
            return self._to_view(
                row[0],
                row[1],
                name=system_project_display_name(row[0].name, row[0].system_key, ordinary_names),
            )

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

    async def create_linked(self, request: ProjectCreate) -> ProjectView:
        workspace_intent_id = request.workspace_intent_id
        if workspace_intent_id is None:
            raise ValueError("linked projects require a workspace intent")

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
                existing_project_id = await self._current_project_for_root(
                    session, canonical_root_key
                )
                if existing_project_id is not None:
                    raise WorkspaceRootAlreadyBound(existing_project_id)

                project = Project(
                    id=uuid4(),
                    name=request.name or intent.display_name,
                    kind=request.kind,
                    primary_workspace_binding_id=uuid4(),
                )
                binding = WorkspaceBinding(
                    id=project.primary_workspace_binding_id,
                    project_id=project.id,
                    kind=request.kind,
                    canonical_root_private=intent.canonical_root_private,
                    canonical_root_key_private=canonical_root_key,
                    display_name=intent.display_name,
                    binding_version=1,
                )
                intent.consumed_at = self._now()
                session.add_all((project, binding))
                await session.flush()
                return self._to_view(project, binding)
        except IntegrityError as error:
            if self._constraint_name(error) != "workspace_bindings_one_current_root_unique":
                raise
            if canonical_root_key is None:
                raise
            existing_project_id = await self._current_project_for_root_in_new_session(
                canonical_root_key
            )
            if existing_project_id is None:
                raise
            raise WorkspaceRootAlreadyBound(existing_project_id) from error

    async def relink(self, project_id: UUID, request: ProjectRelink) -> ProjectView:
        canonical_root_key: str | None = None
        try:
            async with self._session_factory() as session, session.begin():
                project = await session.scalar(
                    select(Project).where(Project.id == project_id).with_for_update()
                )
                if project is None:
                    raise ProjectNotFound()
                if project.kind != ProjectKind.LINKED:
                    raise ProjectKindMismatch(project.id)
                if project.status == ProjectStatus.ARCHIVED:
                    raise ProjectArchived(project.id)

                old_binding = await session.scalar(
                    select(WorkspaceBinding)
                    .where(
                        WorkspaceBinding.id == project.primary_workspace_binding_id,
                        WorkspaceBinding.project_id == project.id,
                    )
                    .with_for_update()
                )
                if old_binding is None:
                    raise ProjectNotFound()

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
                existing_project_id = await self._current_project_for_root(
                    session, canonical_root_key
                )
                if existing_project_id is not None:
                    raise WorkspaceRootAlreadyBound(existing_project_id)

                old_binding.status = WorkspaceBindingStatus.REVOKED
                await session.flush()
                binding = WorkspaceBinding(
                    id=uuid4(),
                    project_id=project.id,
                    kind=ProjectKind.LINKED,
                    canonical_root_private=intent.canonical_root_private,
                    canonical_root_key_private=canonical_root_key,
                    display_name=intent.display_name,
                    binding_version=old_binding.binding_version + 1,
                )
                project.primary_workspace_binding_id = binding.id
                project.status = ProjectStatus.ACTIVE
                intent.consumed_at = self._now()
                session.add(binding)
                await session.flush()
                await session.refresh(project)
                return self._to_view(project, binding)
        except IntegrityError as error:
            if self._constraint_name(error) != "workspace_bindings_one_current_root_unique":
                raise
            if canonical_root_key is None:
                raise
            existing_project_id = await self._current_project_for_root_in_new_session(
                canonical_root_key
            )
            if existing_project_id is None:
                raise
            raise WorkspaceRootAlreadyBound(existing_project_id) from error

    async def list(self, include_archived: bool = False) -> list[ProjectView]:
        statement = self._project_binding_statement().order_by(
            Project.sort_order, Project.created_at
        )
        if not include_archived:
            statement = statement.where(Project.status != ProjectStatus.ARCHIVED)

        async with self._session_factory() as session:
            result = await session.execute(statement)
            ordinary_names = await self._ordinary_project_names(session)
            return [
                self._to_view(
                    project,
                    binding,
                    name=system_project_display_name(
                        project.name, project.system_key, ordinary_names
                    ),
                )
                for project, binding in result.tuples()
            ]

    async def get(self, project_id: UUID) -> ProjectView:
        return await self.refresh_availability(project_id)

    async def refresh_availability(self, project_id: UUID) -> ProjectView:
        """Refresh only the current root's directory metadata for a selected Project."""
        async with self._session_factory() as session:
            async with session.begin():
                project, binding = await self._get_project_and_binding(session, project_id)
                if project.status == ProjectStatus.ARCHIVED:
                    ordinary_names = await self._ordinary_project_names(session)
                    return self._to_view(
                        project,
                        binding,
                        name=system_project_display_name(
                            project.name, project.system_key, ordinary_names
                        ),
                    )

                root_is_available = self._workspace_availability_probe(
                    Path(binding.canonical_root_private)
                )
                project.status = (
                    ProjectStatus.ACTIVE if root_is_available else ProjectStatus.UNAVAILABLE
                )
                binding.status = (
                    WorkspaceBindingStatus.ACTIVE
                    if root_is_available
                    else WorkspaceBindingStatus.MISSING
                )
                await session.flush()
                await session.refresh(project)
                ordinary_names = await self._ordinary_project_names(session)
                response = self._to_view(
                    project,
                    binding,
                    name=system_project_display_name(
                        project.name, project.system_key, ordinary_names
                    ),
                )
            return response

    async def get_runtime_binding(
        self,
        project_id: UUID,
        binding_version: int,
    ) -> RuntimeBindingView:
        async with self._session_factory() as session, session.begin():
            project, binding = await self._get_project_and_binding(session, project_id)
            if project.status == ProjectStatus.ARCHIVED:
                raise ProjectArchived(project.id)

            root_is_available = self._workspace_availability_probe(
                Path(binding.canonical_root_private)
            )
            project.status = (
                ProjectStatus.ACTIVE if root_is_available else ProjectStatus.UNAVAILABLE
            )
            binding.status = (
                WorkspaceBindingStatus.ACTIVE
                if root_is_available
                else WorkspaceBindingStatus.MISSING
            )
            await session.flush()
            await session.refresh(project)
            current_version = binding.binding_version
            current_status = project.status
            current_binding_status = binding.status
            sync_policy_version = binding.sync_policy_version

        if binding_version != current_version:
            raise WorkspaceBindingChanged()
        if (
            current_status != ProjectStatus.ACTIVE
            or current_binding_status != WorkspaceBindingStatus.ACTIVE
        ):
            raise ProjectUnavailable(project_id)
        return RuntimeBindingView(
            project_id=project_id,
            workspace_binding_version=current_version,
            project_status=ProjectStatus.ACTIVE,
            binding_availability="available",
            sync_policy_version=sync_policy_version,
        )

    async def patch(self, project_id: UUID, request: ProjectPatch) -> ProjectView:
        async with self._session_factory() as session, session.begin():
            project, binding = await self._get_project_and_binding(session, project_id)
            if project.status == ProjectStatus.ARCHIVED:
                if request.archive is True:
                    return self._to_view(project, binding)
                raise ProjectArchived(project.id)

            if request.archive is True:
                project.status = ProjectStatus.ARCHIVED
            if request.name is not None:
                project.name = request.name
            if request.sort_order is not None:
                project.sort_order = request.sort_order

            await session.flush()
            await session.refresh(project)
            ordinary_names = await self._ordinary_project_names(session)
            return self._to_view(
                project,
                binding,
                name=system_project_display_name(project.name, project.system_key, ordinary_names),
            )

    @staticmethod
    def _project_binding_statement() -> Select[tuple[Project, WorkspaceBinding]]:
        return select(Project, WorkspaceBinding).join(
            WorkspaceBinding,
            and_(
                WorkspaceBinding.id == Project.primary_workspace_binding_id,
                WorkspaceBinding.project_id == Project.id,
            ),
        )

    async def _get_project_and_binding(
        self,
        session: AsyncSession,
        project_id: UUID,
    ) -> tuple[Project, WorkspaceBinding]:
        result = await session.execute(
            self._project_binding_statement().where(Project.id == project_id)
        )
        row = result.tuples().one_or_none()
        if row is None:
            raise ProjectNotFound()
        return row[0], row[1]

    async def _current_project_for_root(
        self,
        session: AsyncSession,
        canonical_root_key: str,
    ) -> UUID | None:
        project_id = await session.scalar(
            select(WorkspaceBinding.project_id)
            .where(
                WorkspaceBinding.canonical_root_key_private == canonical_root_key,
                WorkspaceBinding.status != WorkspaceBindingStatus.REVOKED,
            )
            .limit(1)
        )
        return project_id if isinstance(project_id, UUID) else None

    async def _current_project_for_root_in_new_session(
        self,
        canonical_root_key: str,
    ) -> UUID | None:
        async with self._session_factory() as session:
            return await self._current_project_for_root(session, canonical_root_key)

    @staticmethod
    async def _ordinary_project_names(session: AsyncSession) -> set[str]:
        result = await session.scalars(select(Project.name).where(Project.system_key.is_(None)))
        return set(result.all())

    @staticmethod
    def _constraint_name(error: IntegrityError) -> str | None:
        diagnostics = getattr(error.orig, "diag", None)
        constraint_name = getattr(diagnostics, "constraint_name", None)
        return constraint_name if isinstance(constraint_name, str) else None

    @staticmethod
    def _to_view(
        project: Project,
        binding: WorkspaceBinding,
        *,
        name: str | None = None,
    ) -> ProjectView:
        return ProjectView(
            id=project.id,
            system_key=project.system_key,
            name=name or project.name,
            kind=project.kind,
            status=project.status,
            sort_order=project.sort_order,
            primary_workspace=WorkspaceBindingView(
                id=binding.id,
                kind=binding.kind,
                display_name=binding.display_name,
                display_path=f"…/{binding.display_name}",
                status=binding.status,
                binding_version=binding.binding_version,
                sync_policy_version=binding.sync_policy_version,
                last_validated_at=binding.last_validated_at,
            ),
            created_at=project.created_at,
            updated_at=project.updated_at,
        )
