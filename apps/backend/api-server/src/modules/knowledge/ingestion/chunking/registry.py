from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.modules.knowledge.representation.formats import FORMATS, format_for_name

ChunkTemplateName = Literal[
    "general",
    "token",
    "laws",
    "book",
    "paper",
    "manual",
    "table",
    "qa",
    "presentation",
    "picture",
    "one",
]
ChunkerKind = Literal["general", "token", "title", "manual", "table", "qa", "page", "one"]


class ChunkingPlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: ChunkTemplateName
    kind: ChunkerKind
    version: str = "ragflow-e2a3e29"
    token_budget: int = Field(default=512, ge=1, le=32_000)
    overlap_percent: int = Field(default=0, ge=0, lt=100)
    delimiters: str = "\n ! ? ; 。 ； ！ ？"
    title_mode: Literal["hierarchy", "group"] | None = None
    hierarchy: int = 0
    include_heading_content: bool = False


class ChunkingTemplate(ChunkingPlan):
    supported_extensions: frozenset[str] = Field(exclude=True)

    def freeze(self) -> ChunkingPlan:
        return ChunkingPlan.model_validate(self.model_dump())


_PDF = frozenset({".pdf"})
_WORD = frozenset({".doc", ".docx"})
_HTML = frozenset({".html", ".htm"})
_TABLES = frozenset({".xls", ".xlsx"})
_SLIDES = frozenset({".ppt", ".pptx"})
_IMAGES = frozenset(item.extension for item in FORMATS if item.family == "image")

# Parser capability declarations from the pinned RAGFlow built-in templates.
_GENERAL = _PDF | _WORD | _HTML | _TABLES | _IMAGES
_DOCUMENT = _PDF | _WORD | _HTML
TEMPLATES: dict[ChunkTemplateName, ChunkingTemplate] = {
    "general": ChunkingTemplate(name="general", kind="general", supported_extensions=_GENERAL),
    "token": ChunkingTemplate(name="token", kind="token", supported_extensions=_GENERAL | _SLIDES),
    "laws": ChunkingTemplate(
        name="laws",
        kind="title",
        supported_extensions=_DOCUMENT,
        title_mode="hierarchy",
        hierarchy=2,
    ),
    "book": ChunkingTemplate(
        name="book",
        kind="title",
        supported_extensions=_DOCUMENT,
        title_mode="hierarchy",
        hierarchy=5,
        include_heading_content=True,
    ),
    "paper": ChunkingTemplate(
        name="paper", kind="title", supported_extensions=_PDF, title_mode="group"
    ),
    "manual": ChunkingTemplate(
        name="manual", kind="manual", supported_extensions=_PDF | _WORD, title_mode="group"
    ),
    "table": ChunkingTemplate(name="table", kind="table", supported_extensions=_TABLES),
    "qa": ChunkingTemplate(name="qa", kind="qa", supported_extensions=_PDF | _TABLES | {".docx"}),
    "presentation": ChunkingTemplate(
        name="presentation", kind="page", supported_extensions=_SLIDES | _PDF
    ),
    "picture": ChunkingTemplate(name="picture", kind="one", supported_extensions=_IMAGES),
    "one": ChunkingTemplate(name="one", kind="one", supported_extensions=_DOCUMENT | _TABLES),
}


def compatible_templates(filename: str) -> tuple[ChunkTemplateName, ...]:
    capability = format_for_name(filename)
    if capability is None:
        return ()
    return tuple(
        name
        for name, template in TEMPLATES.items()
        if capability.extension in template.supported_extensions
    )


def resolve_template(
    filename: str,
    library_template: ChunkTemplateName = "general",
    document_template: ChunkTemplateName | None = None,
) -> ChunkingTemplate:
    capability = format_for_name(filename)
    if capability is None:
        return TEMPLATES[document_template or library_template]
    compatible = compatible_templates(filename)
    if document_template is not None and document_template in compatible:
        return TEMPLATES[document_template]
    if library_template in compatible:
        return TEMPLATES[library_template]
    if capability.family == "slides":
        return TEMPLATES["presentation"]
    if capability.family == "image":
        return TEMPLATES["picture"]
    return TEMPLATES["general"]
