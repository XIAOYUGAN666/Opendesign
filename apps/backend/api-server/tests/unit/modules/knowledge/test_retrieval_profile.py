import pytest
from pydantic import ValidationError

from src.modules.knowledge.retrieval.profile import (
    RepresentationProfile,
    production_representation_profile,
)


def test_profile_is_server_owned_and_limits_are_finite():
    profile = production_representation_profile()
    assert profile.version == "beijing-structured-visual-v1"
    assert profile.text_dimensions == 2048
    assert profile.visual_dimensions == 2560
    assert profile.chunk_budget > profile.chunk_overlap >= 0
    assert 0 < profile.text_payload_byte_budget <= 8064
    for overrides in (
        {"chunk_budget": 0},
        {"chunk_overlap": profile.chunk_budget},
        {"text_payload_byte_budget": 8065},
        {"text_dimensions": 1536},
        {"visual_dimensions": 768},
        {"text_embedding_model": "unsafe"},
        {"modelOverride": "unsafe"},
    ):
        with pytest.raises(ValidationError):
            RepresentationProfile.model_validate({**profile.model_dump(), **overrides})


def test_profile_cannot_be_mutated_per_request():
    profile = production_representation_profile()
    with pytest.raises(ValidationError):
        profile.chunk_budget = 128
