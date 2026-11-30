from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.modules.attachments.schemas import AttachmentPolicy, ClaimRequest, UploadRequest


def test_policy_defaults_and_exact_boundaries():
    policy = AttachmentPolicy()
    assert policy.max_files_per_message == 10
    assert policy.max_file_bytes == 50 * 1024 * 1024
    assert policy.max_message_bytes == 100 * 1024 * 1024
    assert (
        ClaimRequest(message_id="langchain-non-uuid", attachment_ids=[uuid4()]).message_id
        == "langchain-non-uuid"
    )
    with pytest.raises(ValidationError):
        ClaimRequest(message_id=" ", attachment_ids=[])


@pytest.mark.parametrize("filename", ["../逃逸.pdf", "C:\\文件.pdf", "CON", "nul.txt", "x\x00.pdf"])
def test_untrusted_filename_cannot_be_a_path(filename):
    request = UploadRequest(filename=filename, mime_type="application/pdf")
    assert "/" not in request.filename and "\\" not in request.filename
    assert "\x00" not in request.filename
    assert request.filename.split(".")[0].upper() not in {"CON", "NUL"}


def test_contract_rejects_private_fields_and_preserves_chinese():
    assert UploadRequest(filename="结构说明.pdf").filename == "结构说明.pdf"
    with pytest.raises(ValidationError):
        UploadRequest(filename="a", object_key="private")
