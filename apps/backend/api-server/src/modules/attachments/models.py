from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import Base


class ChatAttachment(Base):
    __tablename__ = "chat_attachments"
    __table_args__ = (
        CheckConstraint("size_bytes >= 0", name="chat_attachments_size_nonnegative"),
        CheckConstraint("workspace_binding_version > 0", name="chat_attachments_binding_positive"),
        CheckConstraint(
            "status IN ('uploading','ready','sealed','referenced','failed','cancelled')",
            name="chat_attachments_status",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    principal: Mapped[str] = mapped_column(String(64))
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    workspace_binding_version: Mapped[int] = mapped_column(Integer)
    thread_id: Mapped[UUID] = mapped_column(index=True)
    filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(127))
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    sha256: Mapped[str | None] = mapped_column(String(64))
    object_key: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16), default="uploading")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChatAttachmentReference(Base):
    __tablename__ = "chat_attachment_references"
    thread_id: Mapped[UUID] = mapped_column(primary_key=True)
    message_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    attachment_id: Mapped[UUID] = mapped_column(ForeignKey("chat_attachments.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChatAttachmentExtraction(Base):
    __tablename__ = "chat_attachment_extractions"
    __table_args__ = (
        UniqueConstraint(
            "attachment_id",
            "source_sha256",
            "converter_version",
            "profile",
            name="chat_attachment_extraction_cache_key",
        ),
        CheckConstraint(
            "status IN ('pending','running','ready','empty','failed','unsupported')",
            name="chat_attachment_extractions_status",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    attachment_id: Mapped[UUID] = mapped_column(ForeignKey("chat_attachments.id"))
    source_sha256: Mapped[str] = mapped_column(String(64))
    converter_version: Mapped[str] = mapped_column(String(64))
    profile: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))
    attempt: Mapped[int] = mapped_column(Integer, default=0)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    object_key: Mapped[str | None] = mapped_column(String(120))
    sha256: Mapped[str | None] = mapped_column(String(64))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    error_category: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
