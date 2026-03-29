from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class AttachmentInput:
    name: str
    mime_type: str
    size_bytes: int
    text_content: str = ""


@dataclass(slots=True)
class AttachmentPipelineResult:
    state: str
    accepted: bool
    clipped: bool
    clip_summary: str
    failure_reason: str | None = None


class AttachmentPipeline:
    def __init__(
        self,
        *,
        max_file_bytes: int,
        max_input_chars: int,
        scan_required: bool,
        clip_enabled: bool,
    ) -> None:
        self._max_file_bytes = max_file_bytes
        self._max_input_chars = max_input_chars
        self._scan_required = scan_required
        self._clip_enabled = clip_enabled

    def process(self, item: AttachmentInput) -> AttachmentPipelineResult:
        if self._scan_required and not item.mime_type:
            return AttachmentPipelineResult(
                state="failed",
                accepted=False,
                clipped=False,
                clip_summary="",
                failure_reason="缺少 MIME 类型，无法完成安全扫描",
            )

        if item.size_bytes <= self._max_file_bytes and len(item.text_content) <= self._max_input_chars:
            return AttachmentPipelineResult(
                state="accepted",
                accepted=True,
                clipped=False,
                clip_summary="未触发裁剪",
            )

        if not self._clip_enabled:
            return AttachmentPipelineResult(
                state="rejected",
                accepted=False,
                clipped=False,
                clip_summary="",
                failure_reason="附件超出配额且未启用动态裁剪",
            )

        return AttachmentPipelineResult(
            state="clipped",
            accepted=True,
            clipped=True,
            clip_summary=(
                f"已裁剪: size={item.size_bytes}->{min(item.size_bytes, self._max_file_bytes)}, "
                f"chars={len(item.text_content)}->{min(len(item.text_content), self._max_input_chars)}"
            ),
        )
