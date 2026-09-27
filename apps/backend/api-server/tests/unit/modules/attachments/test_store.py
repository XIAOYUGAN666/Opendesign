from hashlib import sha256
from io import BytesIO
from uuid import uuid4

import pytest

from src.modules.attachments.exceptions import AttachmentIntegrityError, AttachmentTooLarge
from src.modules.attachments.store import AttachmentStore


def test_store_exact_limit_never_overwrites_and_verifies(tmp_path):
    store = AttachmentStore(tmp_path)
    attachment_id = uuid4()
    payload = b"\x00\xfforiginal\r\n"
    saved = store.put(attachment_id, BytesIO(payload), max_bytes=len(payload))
    assert saved.size_bytes == len(payload)
    assert saved.sha256 == sha256(payload).hexdigest()
    with store.open_verified(saved.object_key, sha256=saved.sha256) as stream:
        assert stream.read() == payload
    with pytest.raises(FileExistsError):
        store.put(attachment_id, BytesIO(b"replacement"), max_bytes=20)
    with pytest.raises(AttachmentIntegrityError):
        store.open_verified(saved.object_key, sha256="0" * 64)


def test_oversize_never_publishes_and_empty_original_is_valid(tmp_path):
    store = AttachmentStore(tmp_path)
    attachment_id = uuid4()
    with pytest.raises(AttachmentTooLarge):
        store.put(attachment_id, BytesIO(b"12345"), max_bytes=4)
    assert not list(tmp_path.rglob("original"))
    saved = store.put(attachment_id, BytesIO(b""), max_bytes=4)
    assert saved.size_bytes == 0


@pytest.mark.parametrize(
    "key", ["../secret", "C:/secret", "/secret", "x/../../secret", "x\\secret"]
)
def test_store_rejects_escape(tmp_path, key):
    with pytest.raises(AttachmentIntegrityError):
        AttachmentStore(tmp_path).open_verified(key, sha256="0" * 64)
