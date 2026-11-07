"""Compatibility-qualified budgets, not an enabled ingestion runtime.

The 2026-09-12 measurements and scope are recorded in the compatibility README.
20 files is the tested application batch cap, not a claim about the vendor's
documented 200-file maximum. Archive budgets follow the plan's bounded formulas.
"""

from dataclasses import dataclass
from pathlib import PurePath

from src.modules.knowledge.retrieval.profile import RepresentationProfile


@dataclass(frozen=True, slots=True)
class MinerUProviderPolicy:
    accepted_extensions: frozenset[str]
    max_submission_bytes: int
    max_submission_pages: int
    max_batch_files: int
    pdf_segment_target_bytes: int
    pdf_overlap_pages: int

    def accepts_filename(self, filename: str) -> bool:
        """Check a candidate suffix only; intake must separately inspect bytes."""
        return PurePath(filename).suffix.lower() in self.accepted_extensions

    def requires_pdf_segmentation(self, *, source_bytes: int, page_count: int) -> bool:
        if source_bytes <= 0 or page_count <= 0:
            raise ValueError("source measurements must be positive")
        return source_bytes > self.max_submission_bytes or page_count > self.max_submission_pages

    def accepts_batch_size(self, file_count: int) -> bool:
        if file_count <= 0:
            raise ValueError("batch size must be positive")
        return file_count <= self.max_batch_files


MINERU_POLICY = MinerUProviderPolicy(
    accepted_extensions=frozenset(
        {
            ".pdf",
            ".png",
            ".jpg",
            ".jpeg",
            ".jp2",
            ".webp",
            ".gif",
            ".bmp",
            ".doc",
            ".docx",
            ".ppt",
            ".pptx",
            ".html",
            ".htm",
            ".xls",
            ".xlsx",
        }
    ),
    max_submission_bytes=200_000_000,
    max_submission_pages=200,
    max_batch_files=20,
    pdf_segment_target_bytes=180 * 1024 * 1024,
    pdf_overlap_pages=2,
)


@dataclass(frozen=True, slots=True)
class ArchivePolicy:
    max_entries: int
    max_single_entry_bytes: int
    max_total_expanded_bytes: int
    max_path_depth: int
    max_compression_ratio: int


ARCHIVE_POLICY = ArchivePolicy(
    max_entries=4096,
    max_single_entry_bytes=536_870_912,
    max_total_expanded_bytes=4_294_967_296,
    max_path_depth=32,
    # ceil(4 * 93.42474489795919), bounded to the plan's [200, 1000] range.
    max_compression_ratio=374,
)


@dataclass(frozen=True, slots=True)
class QdrantWritePolicy:
    max_point_json_bytes: int
    max_request_json_bytes: int
    max_batch_points: int
    max_parallel_writes: int


QDRANT_WRITE_POLICY = QdrantWritePolicy(
    max_point_json_bytes=131_072,
    max_request_json_bytes=8_388_608,
    max_batch_points=64,
    max_parallel_writes=2,
)


@dataclass(frozen=True, slots=True)
class BeijingProfile:
    region: str = "cn-beijing"
    text_dimensions: int = RepresentationProfile.model_fields["text_dimensions"].default
    visual_dimensions: int = RepresentationProfile.model_fields["visual_dimensions"].default
    text_model: str = RepresentationProfile.model_fields["text_embedding_model"].default
    visual_model: str = RepresentationProfile.model_fields["visual_embedding_model"].default
    rerank_model: str = "qwen3-rerank"
    visual_rerank_model: str = "qwen3-vl-rerank"
    text_token_limit: int = 8192
    visual_text_token_limit: int = 32000
    rerank_token_limit: int = 4000
    visual_rerank_token_limit: int = 8000
    rerank_request_token_limit: int = 16000
    visual_rerank_request_token_limit: int = 120000
    max_request_bytes: int = 8_000_000


BEIJING_PROFILE = BeijingProfile()
