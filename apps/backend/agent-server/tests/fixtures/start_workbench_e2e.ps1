$ErrorActionPreference = "Stop"

# The in-memory LangGraph runtime persists relative to its working directory.
# This exact ignored directory belongs to the deterministic E2E fixture; clear
# it before each Playwright-owned server so runs cannot bleed into one another.
$persistencePath = Join-Path $PSScriptRoot ".langgraph_api"
if (Test-Path -LiteralPath $persistencePath) {
  Remove-Item -LiteralPath $persistencePath -Recurse -Force
}

& uv run --project ../.. langgraph dev --config workbench.langgraph.json --no-browser --no-reload --host 127.0.0.1 --port 8123
exit $LASTEXITCODE
