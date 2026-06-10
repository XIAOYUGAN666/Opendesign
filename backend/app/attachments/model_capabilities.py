from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

AttachmentKind = Literal["image", "pdf", "text"]


@dataclass(frozen=True, slots=True)
class ModelAttachmentCapability:
    name: str
    image: bool
    pdf: bool
    text: bool
    max_file_bytes: int = 20 * 1024 * 1024
    max_pdf_pages: int = 20
    max_text_chars: int = 80_000
    native_pdf: bool = False

    def supports(self, kind: AttachmentKind) -> bool:
        return bool(getattr(self, kind))


class AttachmentCapabilityRegistry:
    def __init__(
        self,
        models: list[ModelAttachmentCapability],
        default_model: str,
        *,
        include_missing_default: bool = True,
    ) -> None:
        self.models = list(models)
        self._by_name = {model.name: model for model in self.models}
        if default_model not in self._by_name:
            fallback = ModelAttachmentCapability(
                name=default_model,
                image=False,
                pdf=False,
                text=include_missing_default,
            )
            if include_missing_default:
                self.models.append(fallback)
                self._by_name[default_model] = fallback
            self.default_model = fallback
        else:
            self.default_model = self._by_name[default_model]

    @classmethod
    def from_policy(
        cls, policy: dict[str, Any], *, default_model: str
    ) -> "AttachmentCapabilityRegistry":
        raw_models = policy.get("models", {})
        models: list[ModelAttachmentCapability] = []
        has_models_config = "models" in policy
        if isinstance(raw_models, dict):
            for name, raw in raw_models.items():
                data = raw if isinstance(raw, dict) else {}
                models.append(
                    ModelAttachmentCapability(
                        name=str(name),
                        image=bool(data.get("image", False)),
                        pdf=bool(data.get("pdf", False)),
                        text=bool(data.get("text", False)),
                        max_file_bytes=int(data.get("max_file_bytes", 20 * 1024 * 1024)),
                        max_pdf_pages=int(data.get("max_pdf_pages", 20)),
                        max_text_chars=int(data.get("max_text_chars", 80_000)),
                        native_pdf=bool(data.get("native_pdf", False)),
                    )
                )
        if not models and not has_models_config:
            models.append(
                ModelAttachmentCapability(
                    name=default_model,
                    image=False,
                    pdf=False,
                    text=True,
                )
            )
        return cls(models, default_model, include_missing_default=not has_models_config)

    def for_model(self, model_name: str) -> ModelAttachmentCapability | None:
        return self._by_name.get(model_name)

    def supporting_models(self, kind: AttachmentKind) -> list[str]:
        return [model.name for model in self.models if model.supports(kind)]

    def to_dict(self) -> dict[str, Any]:
        return {
            "default_model": self.default_model.name,
            "models": [asdict(model) for model in self.models],
        }
