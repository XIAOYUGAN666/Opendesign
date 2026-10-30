"""Bounded, read-only evidence from an already admitted sandbox operation."""

import base64
import json
import posixpath
from dataclasses import dataclass

LIMIT = 256 * 1024

# Fixed program: user paths are passed only as encoded data, never shell syntax.
SNAPSHOT_PROGRAM = r"""
import os,sys,stat,json,base64
p=base64.b64decode(sys.argv[1]).decode('utf-8')
limit=int(sys.argv[2])
def identity(s): return [s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns]
parent=None
try:
 if not p.startswith('/workspace/') or '..' in p.split('/'): raise ValueError()
 parent=os.open('/workspace',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 for part in p.split('/')[2:-1]:
  child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent)
  os.close(parent)
  parent=child
 leaf=p.rsplit('/',1)[-1]
 try: before=os.stat(leaf,dir_fd=parent,follow_symlinks=False)
 except FileNotFoundError:
  print(json.dumps({'missing':True}));sys.exit(0)
 if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1: raise ValueError()
 if before.st_size>limit:
  print(json.dumps({'reason':'too_large'}));sys.exit(0)
 fd=os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent)
 with os.fdopen(fd,'rb') as f:
  if identity(os.fstat(f.fileno()))!=identity(before): raise ValueError()
  data=f.read(limit+1)
  if len(data)>limit: raise ValueError()
  if identity(os.fstat(f.fileno()))!=identity(before): raise ValueError()
 if identity(os.stat(leaf,dir_fd=parent,follow_symlinks=False))!=identity(before): raise ValueError()
 data.decode('utf-8')
 if b'\x00' in data: raise ValueError()
 print(json.dumps({'data':base64.b64encode(data).decode('ascii'),'identity':identity(before)}))
except Exception:
 print(json.dumps({'reason':'capture_failed'}))
finally:
 if parent is not None: os.close(parent)
"""


@dataclass(frozen=True)
class FileSnapshot:
    data: bytes | None = None
    identity: tuple[int, ...] | None = None
    missing: bool = False
    reason: str | None = None


async def capture_file_snapshot(
    sandbox, virtual_path: str, *, limit_bytes: int = LIMIT
) -> FileSnapshot:
    if (
        not virtual_path.startswith("/workspace/")
        or posixpath.normpath(virtual_path) != virtual_path
    ):
        return FileSnapshot(reason="not_public")
    program = base64.b64encode(SNAPSHOT_PROGRAM.encode()).decode()
    encoded_path = base64.b64encode(virtual_path.encode()).decode()
    command = f"python3 -c \"import base64;exec(base64.b64decode('{program}'))\" '{encoded_path}' {limit_bytes}"
    response = await sandbox.commands.run(command, timeout=10)
    if response.exit_code != 0:
        return FileSnapshot(reason="capture_failed")
    payload = json.loads(response.stdout)
    if payload.get("missing") is True:
        return FileSnapshot(missing=True)
    if payload.get("reason"):
        return FileSnapshot(reason=payload["reason"])
    data = base64.b64decode(payload["data"], validate=True)
    if len(data) > limit_bytes:
        return FileSnapshot(reason="too_large")
    return FileSnapshot(data=data, identity=tuple(payload["identity"]))


def verify_edit(
    before: bytes,
    after: bytes,
    old: str,
    new: str,
    replace_all: bool,
    occurrences: int | None,
) -> bool:
    # Verify the installed backend's documented match-driven line-ending behavior.
    # This does not perform a write or replace the official execution method.
    text = before.decode("utf-8")
    if not old:
        return False
    old_lf, new_lf = old.replace("\r\n", "\n"), new.replace("\r\n", "\n")
    candidates = (
        (old, new),
        (old_lf.replace("\n", "\r\n"), new_lf.replace("\n", "\r\n")),
        (old_lf, new_lf),
    )
    for candidate_old, candidate_new in candidates:
        count = text.count(candidate_old)
        if count:
            if (not replace_all and count != 1) or occurrences != count:
                return False
            return (
                text.replace(
                    candidate_old, candidate_new, count if replace_all else 1
                ).encode("utf-8")
                == after
            )
    return False
