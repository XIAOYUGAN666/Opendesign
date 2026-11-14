"""Derive the Windows Credential Manager target from the signed slot identity."""

import ctypes
import os
from ctypes import wintypes

from ..package.trust import canonical_bytes, digest


def slot_target(source: str, package: str, field: str) -> str:
    return "plugin-runtime/slot/" + digest(canonical_bytes([source, package, field])).removeprefix("sha256:")


class _Credential(ctypes.Structure):
    _fields_ = [
        ("flags", wintypes.DWORD),
        ("type", wintypes.DWORD),
        ("target", wintypes.LPWSTR),
        ("comment", wintypes.LPWSTR),
        ("last_written", wintypes.FILETIME),
        ("size", wintypes.DWORD),
        ("blob", ctypes.c_void_p),
        ("persist", wintypes.DWORD),
        ("attribute_count", wintypes.DWORD),
        ("attributes", ctypes.c_void_p),
        ("alias", wintypes.LPWSTR),
        ("username", wintypes.LPWSTR),
    ]


def _store():
    if os.name != "nt":
        raise OSError("credentialStoreUnavailable")
    store = ctypes.WinDLL("advapi32", use_last_error=True)
    store.CredReadW.argtypes = (
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
        ctypes.POINTER(ctypes.POINTER(_Credential)),
    )
    store.CredDeleteW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD)
    store.CredFree.argtypes = (ctypes.c_void_p,)
    store.CredFree.restype = None
    return store


def read_slot(source: str, package: str, field: str) -> bytes | None:
    store = _store()
    credential = ctypes.POINTER(_Credential)()
    if not store.CredReadW(slot_target(source, package, field), 1, 0, ctypes.byref(credential)):
        if ctypes.get_last_error() == 1168:
            return None
        raise OSError("credentialReadFailed")
    try:
        value = credential.contents
        return ctypes.string_at(value.blob, value.size)
    finally:
        store.CredFree(credential)


def delete_slot(source: str, package: str, field: str) -> None:
    store = _store()
    if not store.CredDeleteW(slot_target(source, package, field), 1, 0):
        if ctypes.get_last_error() != 1168:
            raise OSError("credentialDeleteFailed")
