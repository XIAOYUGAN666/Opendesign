from src.interfaces.api.app_factory import create_app

try:
    app = create_app()
except Exception:  # noqa: BLE001 -- configuration values must not enter startup tracebacks.
    raise RuntimeError("api_server_configuration_invalid") from None
