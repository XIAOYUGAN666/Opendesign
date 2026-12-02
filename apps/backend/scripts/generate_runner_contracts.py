"""Generate runner consumer models from the Rust owner's exported JSON Schema."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
command = [
    sys.executable, "-m", "datamodel_code_generator",
    "--input", str(ROOT / "schema/runner-contract.schema.json"),
    "--input-file-type", "jsonschema",
    "--output-model-type", "pydantic_v2.BaseModel",
    "--output", str(ROOT / "src/agent/execution/contracts_generated.py"),
    "--target-python-version", "3.12", "--snake-case-field", "--field-constraints",
    "--enum-field-as-literal", "all", "--extra-fields", "forbid",
    "--allow-population-by-field-name", "--disable-timestamp", "--no-allow-remote-refs",
    "--formatters", "builtin", "--use-default", "--strict-nullable", "--collapse-root-models",
]
if "--check" in sys.argv[1:]:
    command.append("--check")
raise SystemExit(subprocess.call(command, cwd=ROOT))
