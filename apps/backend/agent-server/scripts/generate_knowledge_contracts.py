"""Generate the Agent consumer of the Business API knowledge contract."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
command = [
    sys.executable, "-m", "datamodel_code_generator",
    "--input", str(ROOT.parent / "api-server/schema/knowledge-agent.openapi.json"),
    "--input-file-type", "openapi", "--output-model-type", "pydantic_v2.BaseModel",
    "--output", str(ROOT / "app/agent/params/subagents/knowledge_researcher/contracts_generated.py"),
    "--target-python-version", "3.12", "--snake-case-field", "--field-constraints",
    "--enum-field-as-literal", "all", "--extra-fields", "forbid",
    "--allow-population-by-field-name", "--disable-timestamp",
    "--no-allow-remote-refs", "--formatters", "builtin",
    "--use-default", "--strict-nullable", "--collapse-root-models",
]
if "--check" in sys.argv:
    command.append("--check")
raise SystemExit(subprocess.call(command, cwd=ROOT))
