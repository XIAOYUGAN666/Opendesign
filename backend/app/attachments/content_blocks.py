from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from langchain_core.messages import AnyMessage, HumanMessage


def _safe_path(root: str | Path, relative_path: str | Path) -> Path:
    root_path = Path(root).expanduser().resolve()
    raw_path = Path(relative_path)
    candidate = raw_path if raw_path.is_absolute() else root_path / raw_path
    resolved = candidate.resolve()
    resolved.relative_to(root_path)
    return resolved


def _read_text(root: str | Path, relative_path: str | Path) -> str:
    return _safe_path(root, relative_path).read_text(encoding="utf-8")


def _display_name(attachment: dict[str, Any]) -> str:
    return str(
        attachment.get("display_name")
        or attachment.get("original_name")
        or attachment.get("attachment_id")
        or "attachment"
    )


def _existing_text_blocks(content: Any) -> list[dict[str, Any]]:
    if isinstance(content, list):
        return list(content)
    return [{"type": "text", "text": str(content or "")}]


def _dedupe_attachments(attachments: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[Any, Any, Any]] = set()
    result: list[dict[str, Any]] = []
    for attachment in attachments:
        if not isinstance(attachment, dict):
            continue
        key = (
            attachment.get("attachment_id"),
            attachment.get("storage_path"),
            attachment.get("extracted_text_path"),
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(attachment)
    return result


def build_attachment_content_blocks(
    text: Any,
    attachments: Sequence[dict[str, Any]],
    storage_root: str | Path,
) -> list[dict[str, Any]]:
    blocks = _existing_text_blocks(text)
    for attachment in _dedupe_attachments(attachments):
        if attachment.get("status") != "ready":
            continue

        kind = attachment.get("kind")
        name = _display_name(attachment)
        if kind in {"text", "pdf"} and attachment.get("extracted_text_path"):
            try:
                extracted_text = _read_text(storage_root, attachment["extracted_text_path"])
            except (OSError, ValueError) as exc:
                blocks.append(
                    {
                        "type": "text",
                        "text": f"[Attachment read failed: {name}] {exc}",
                    }
                )
                continue
            blocks.append(
                {
                    "type": "text",
                    "text": f"[Attachment: {name}]\n{extracted_text}",
                }
            )
            continue

        if kind == "image" and attachment.get("storage_path"):
            try:
                image_path = _safe_path(storage_root, attachment["storage_path"])
            except (OSError, ValueError) as exc:
                blocks.append(
                    {
                        "type": "text",
                        "text": f"[Attachment read failed: {name}] {exc}",
                    }
                )
                continue
            blocks.append(
                {
                    "type": "image",
                    "source_type": "path",
                    "path": str(image_path),
                    "mime_type": attachment.get("mime_type") or "application/octet-stream",
                }
            )
    return blocks


def project_latest_human_with_attachments(
    messages: Sequence[AnyMessage],
    pending_attachments: Sequence[dict[str, Any]],
    pending_attachment_reads: Sequence[dict[str, Any]],
    storage_root: str | Path,
) -> list[AnyMessage]:
    attachments = _dedupe_attachments(
        [*list(pending_attachments or []), *list(pending_attachment_reads or [])]
    )
    projected = list(messages)
    if not attachments:
        return projected

    for index in range(len(projected) - 1, -1, -1):
        message = projected[index]
        if not isinstance(message, HumanMessage):
            continue
        projected[index] = message.model_copy(
            update={
                "content": build_attachment_content_blocks(
                    message.content,
                    attachments,
                    storage_root,
                )
            }
        )
        break
    return projected
