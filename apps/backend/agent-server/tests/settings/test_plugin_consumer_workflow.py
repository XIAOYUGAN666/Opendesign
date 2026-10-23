"""Consumer CI must test actual common artifacts, never fabricate legacy receipts."""

import re
from pathlib import Path

import yaml

WORKFLOW = (
    Path(__file__).resolve().parents[5] / ".github/workflows/build-rhino-plugin.yml"
)


def document():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def test_consumer_builds_from_a_pinned_independent_plugin_checkout():
    steps = document()["jobs"]["build-and-verify"]["steps"]
    checkouts = [
        step for step in steps if step.get("uses", "").startswith("actions/checkout@")
    ]
    plugin = next(
        (
            step
            for step in checkouts
            if step.get("with", {}).get("repository")
            == "XIAOYUGAN666/opendesign-plugins"
        ),
        None,
    )
    assert plugin is not None, (
        "consumer still builds the retired main-repository Provider"
    )
    assert re.fullmatch(r"[a-f0-9]{40}", plugin["with"]["ref"])
    paths = [step["with"]["path"] for step in checkouts]
    assert len(paths) == 2 and len(set(paths)) == 2
    assert all("/" not in path and "\\" not in path for path in paths)
    assert all(step["with"].get("persist-credentials") is False for step in checkouts)


def test_common_builder_exports_both_verified_inputs_before_the_agent_test():
    steps = document()["jobs"]["build-and-verify"]["steps"]
    producers = [
        (index, step.get("run", ""))
        for index, step in enumerate(steps)
        if "scripts/build_artifact.py" in step.get("run", "")
    ]
    assert len(producers) == 1, "one common builder must own the archive/receipt pair"
    index, build = producers[0]
    assert "--release-sequence" in build
    assert "unsigned-receipt.json" in build
    assert "RHINO_RELEASE_ARCHIVE=" in build
    assert "RHINO_RELEASE_TEST_RECEIPT=" in build
    consumer = next(
        i
        for i, step in enumerate(steps)
        if "pytest" in step.get("run", "")
        and "tests/integration/test_rhino_release_process.py" in step["run"]
    )
    assert index < consumer
    assert any(
        "RHINO_BRIDGE_TEST_HOST=" in step.get("run", "")
        for step in steps[: consumer + 1]
    )


def test_consumer_ci_has_no_release_or_signing_authority():
    workflow = document()
    assert workflow["permissions"] == {"contents": "read"}
    assert "publish" not in workflow["jobs"]
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "gh release" not in text
    assert "secrets." not in text
    assert "apps/backend/plugins/rhino" not in text


def test_consumer_host_test_targets_exist_after_retirement():
    root = WORKFLOW.parents[2]
    targets = [
        target
        for step in document()["jobs"]["build-and-verify"]["steps"]
        if "cargo test" in step.get("run", "")
        for target in re.findall(r"--test\s+([a-z0-9_]+)", step["run"])
    ]
    assert targets, "consumer must validate current Host trust boundaries"
    for target in targets:
        assert (root / "apps/desktop/src-tauri/tests" / f"{target}.rs").is_file(), target
