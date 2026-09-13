"""Build an unsigned review artifact from frozen, hash-verified Windows inputs.

Signing/publication are separate explicit release steps. This tool never reads
credentials, mutates a previous build, or imports the legacy Provider.
"""

import argparse
import asyncio
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tomllib
import urllib.parse
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

import httpx
from packaging.requirements import Requirement
from packaging.tags import sys_tags
from packaging.utils import canonicalize_name, parse_wheel_filename

from dlubal_rfem_mcp.core.catalog import canonical_json
from dlubal_rfem_mcp.core.config import Credential
from dlubal_rfem_mcp.core.identity import provider_build_id

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = {
    "filename": "python-3.12.10-embed-amd64.zip",
    "url": "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip",
    "byteLength": 11133606,
    "sha256": "sha256:4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3",
    "checksumSource": "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip.spdx.json",
}


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def verify_download(path: Path, record: dict) -> None:
    if path.stat().st_size != record["byteLength"]:
        raise ValueError("artifactDigestMismatch")
    with path.open("rb") as stream:
        actual = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != record["sha256"]:
        raise ValueError("artifactDigestMismatch")


def download(record: dict, cache: Path) -> Path:
    url = urllib.parse.urlsplit(record["url"])
    if (
        url.scheme != "https"
        or url.hostname not in {"www.python.org", "files.pythonhosted.org"}
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError("invalidDownloadOrigin")
    name = Path(url.path).name
    target = cache / name
    if not target.exists():
        temporary = cache / f"{uuid.uuid4()}.download"
        try:
            with (
                httpx.stream(
                    "GET", record["url"], timeout=60, follow_redirects=False
                ) as response,
                temporary.open("xb") as output,
            ):
                response.raise_for_status()
                if str(response.url) != record["url"]:
                    raise ValueError("unexpectedRedirect")
                remaining = record["byteLength"]
                for chunk in response.iter_bytes(65536):
                    remaining -= len(chunk)
                    if remaining < 0:
                        raise ValueError("artifactDigestMismatch")
                    output.write(chunk)
            verify_download(temporary, record)
            temporary.rename(target)
        finally:
            temporary.unlink(missing_ok=True)
    verify_download(target, record)
    return target


def extract_verified_zip(
    source: Path, destination: Path, *, wheel=False, replace_existing=False
) -> None:
    seen = set()
    with zipfile.ZipFile(source) as archive:
        for entry in archive.infolist():
            name = entry.orig_filename.rstrip("/")
            parts = name.split("/")
            if (
                not name
                or "\\" in name
                or ":" in name
                or name.startswith("/")
                or any(part in {"", ".", ".."} for part in parts)
            ):
                raise ValueError("unsafeArchive")
            if (
                name.lower() in seen
                or (entry.external_attr >> 16) & 0o170000 == 0o120000
            ):
                raise ValueError("unsafeArchive")
            seen.add(name.lower())
            relative = PurePosixPath(name)
            # Wheel installation scheme: scripts are not part of this managed service.
            if wheel and parts[0].endswith(".data"):
                if len(parts) < 3:
                    if entry.is_dir():
                        continue
                    raise ValueError("invalidWheelLayout")
                if parts[1] in {"scripts", "headers"}:
                    continue
                if parts[1] not in {"purelib", "platlib", "data"}:
                    raise ValueError("invalidWheelLayout")
                relative = PurePosixPath(*parts[2:])
            if relative.suffix.lower() in {".exe", ".com", ".bat", ".cmd", ".ps1"} and (
                wheel
                or relative.as_posix()
                not in {"python.exe", "runtime/python/python.exe"}
            ):
                continue
            if "__pycache__" in relative.parts or relative.suffix == ".pyc":
                continue
            target = destination.joinpath(*relative.parts)
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if entry.file_size > 256 * 1024 * 1024:
                raise ValueError("oversizedArchiveMember")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as input_stream:
                content = input_stream.read(entry.file_size + 1)
            if len(content) != entry.file_size:
                raise ValueError("unsafeArchive")
            if target.exists():
                if target.read_bytes() != content:
                    if not replace_existing:
                        raise ValueError("wheelFileCollision")
                    target.write_bytes(content)
                continue
            with target.open("xb") as output:
                output.write(content)


def create_lock() -> dict:
    if sys.platform != "win32" or sys.version_info[:3] != (3, 12, 10):
        raise ValueError("buildRequiresFrozenWindowsPython")
    exported = subprocess.check_output(
        [
            "uv",
            "export",
            "--frozen",
            "--no-dev",
            "--no-emit-project",
            "--no-hashes",
            "--format",
            "requirements-txt",
        ],
        cwd=ROOT,
        text=True,
    )
    resolved = []
    for line in exported.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        requirement = Requirement(line)
        if requirement.marker is None or requirement.marker.evaluate():
            resolved.append(requirement)
    lock = tomllib.loads((ROOT / "uv.lock").read_text("utf-8"))
    tags = {tag: index for index, tag in enumerate(sys_tags())}
    wheels = []
    for requirement in resolved:
        package = next(
            package
            for package in lock["package"]
            if canonicalize_name(package["name"]) == canonicalize_name(requirement.name)
            and package["version"] in requirement.specifier
        )
        candidates = []
        for wheel in package.get("wheels", []):
            filename = Path(urllib.parse.urlsplit(wheel["url"]).path).name
            wheel_tags = parse_wheel_filename(filename)[3]
            priorities = [tags[tag] for tag in wheel_tags if tag in tags]
            if priorities:
                candidates.append((min(priorities), filename, wheel))
        if not candidates:
            raise ValueError(f"missingFrozenWheel:{package['name']}")
        _, filename, wheel = min(candidates)
        wheels.append(
            {
                "name": package["name"],
                "version": package["version"],
                "filename": filename,
                "url": wheel["url"],
                "sha256": wheel["hash"],
                "byteLength": wheel["size"],
            }
        )
    return {
        "schemaVersion": 1,
        "python": RUNTIME,
        "platform": "windows-x86_64-cp312",
        "wheels": sorted(wheels, key=lambda item: item["name"]),
    }


async def discover(staging: Path, build_id: str, data_root: Path) -> list[dict]:
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport

    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    token = uuid.uuid4().hex + uuid.uuid4().hex
    connector = "ci_" + uuid.uuid4().hex
    envelope = {
        "schemaVersion": 1,
        "connectorInstanceId": connector,
        "generation": 1,
        "bind": {"host": "127.0.0.1", "port": port, "path": "/mcp"},
        "bearerToken": token,
        "credential": {
            "fieldId": "dlubal-api-key",
            "revision": 1,
            "value": "build-only-no-rfem-request",
        },
        "data": {"executionDatabase": str(data_root / "execution.sqlite3")},
        "software": {"safeIdentity": "si_" + "0" * 32, "build": "6.14.0013.249"},
        "providerBuildId": build_id,
    }
    env = {
        name: os.environ[name]
        for name in (
            "SystemRoot",
            "WINDIR",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "APPDATA",
            "LOCALAPPDATA",
        )
        if name in os.environ
    }
    process = await asyncio.create_subprocess_exec(
        str(staging / "runtime/python/python.exe"),
        "-I",
        "-s",
        "-B",
        "-m",
        "dlubal_rfem_mcp.managed_bootstrap",
        cwd=staging,
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        process.stdin.write(canonical_json(envelope))
        await process.stdin.drain()
        process.stdin.close()
        ready = json.loads(await asyncio.wait_for(process.stdout.readline(), 30))
        if ready != {
            "schemaVersion": 1,
            "kind": "ready",
            "connectorInstanceId": connector,
            "generation": 1,
            "providerBuildId": build_id,
            "port": port,
        }:
            raise ValueError("invalidReady")
        async with Client(
            StreamableHttpTransport(f"http://127.0.0.1:{port}/mcp", auth=token)
        ) as client:
            return [
                tool.model_dump(mode="json", by_alias=True, exclude_none=True)
                for tool in await client.list_tools()
            ]
    finally:
        if process.returncode is None:
            process.kill()
        await process.wait()


def build(output: Path, cache: Path) -> Path:
    locked = json.loads((ROOT / "packaging/runtime-lock.json").read_text("utf-8"))
    if locked != create_lock():
        raise ValueError("runtimeLockDrift")
    output.mkdir(parents=True, exist_ok=False)
    cache.mkdir(parents=True, exist_ok=True)
    staging = output / "artifact"
    interpreter = staging / "runtime/python"
    interpreter.mkdir(parents=True)
    extract_verified_zip(download(locked["python"], cache), interpreter)
    site_packages = interpreter / "Lib/site-packages"
    with ThreadPoolExecutor(max_workers=4) as pool:
        archives = list(
            pool.map(lambda wheel: download(wheel, cache), locked["wheels"])
        )
    archives_by_name = dict(
        zip((item["name"] for item in locked["wheels"]), archives, strict=True)
    )
    for package_name, archive in archives_by_name.items():
        if package_name != "dlubal-api":
            extract_verified_zip(archive, site_packages, wheel=True)
    # Match normal package installation semantics: the first-party adapter owns
    # its vendored generated protobuf modules after its dependencies are installed.
    extract_verified_zip(
        archives_by_name["dlubal-api"], site_packages, wheel=True, replace_existing=True
    )
    (interpreter / "python312._pth").write_text(
        "python312.zip\n.\nLib/site-packages\nimport site\n", encoding="utf-8"
    )
    for source in (ROOT / "dlubal_rfem_mcp").rglob("*.py"):
        target = site_packages / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    for relative in (
        "pyproject.toml",
        "uv.lock",
        "packaging/runtime-lock.json",
        "packaging/release-input.json",
    ):
        target = site_packages / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    build_id = provider_build_id(site_packages / "dlubal_rfem_mcp")
    tools = asyncio.run(discover(staging, build_id, output))
    preview = {
        "normalizationVersion": 1,
        "tools": sorted(tools, key=lambda tool: tool["name"]),
    }
    if len(tools) != 8:
        raise ValueError("incompleteToolCatalog")
    (staging / "tool-preview.json").write_bytes(canonical_json(preview))
    field = Credential.model_json_schema()["properties"]["value"]
    configuration = {
        "type": "object",
        "additionalProperties": False,
        "required": ["dlubal-api-key"],
        "properties": {"dlubal-api-key": field},
    }
    (staging / "configuration.schema.json").write_bytes(canonical_json(configuration))
    packages = [
        {
            "SPDXID": "SPDXRef-" + item["name"],
            "name": item["name"],
            "versionInfo": item["version"],
            "downloadLocation": item["url"],
            "filesAnalyzed": False,
            "licenseConcluded": "NOASSERTION",
            "checksums": [{"algorithm": "SHA256", "checksumValue": item["sha256"][7:]}],
        }
        for item in locked["wheels"]
    ]
    sbom = {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": "dlubal-rfem",
        "documentNamespace": "https://github.com/XIAOYUGAN666/Opendesign/sbom/"
        + build_id[7:],
        "creationInfo": {
            "created": "2026-09-12T00:00:00Z",
            "creators": ["Tool: build-plugin-v1"],
        },
        "packages": packages,
    }
    (staging / "sbom.spdx.json").write_bytes(canonical_json(sbom))
    (staging / "NOTICES.txt").write_text(
        "Dlubal RFEM Provider. See runtime/python/LICENSE.txt and each installed distribution's *.dist-info license files.\nOfficial origin: dlubal-mcp 1.0.14; maintained RFEM-only source.\n",
        encoding="utf-8",
    )
    files = [
        {
            "path": path.relative_to(staging).as_posix(),
            "byteLength": path.stat().st_size,
            "sha256": digest(path.read_bytes()),
        }
        for path in sorted(staging.rglob("*"))
        if path.is_file()
    ]
    inventory = canonical_json({"schemaVersion": 1, "files": files})
    (staging / "files.json").write_bytes(inventory)
    release = json.loads((ROOT / "packaging/release-input.json").read_text("utf-8"))
    release.update(
        providerBuildId=build_id,
        toolCatalogDigest=digest(canonical_json(preview)),
        filesDigest=digest(inventory),
        sbomDigest=digest(canonical_json(sbom)),
    )
    (staging / "release.json").write_bytes(canonical_json(release))
    name = f"dlubal-rfem-{release['pluginVersion']}-{release['artifactVariantId']}.zip"
    with zipfile.ZipFile(
        output / name, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for path in sorted(staging.rglob("*")):
            if path.is_file():
                info = zipfile.ZipInfo(
                    path.relative_to(staging).as_posix(),
                    date_time=(1980, 1, 1, 0, 0, 0),
                )
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, path.read_bytes(), compresslevel=9)
    return output / name


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lock", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    if args.lock:
        (ROOT / "packaging/runtime-lock.json").write_bytes(
            canonical_json(create_lock())
        )
    else:
        if not args.output or not args.cache:
            parser.error("--output and --cache required")
        print(build(args.output.resolve(), args.cache.resolve()).name)


if __name__ == "__main__":
    main()
