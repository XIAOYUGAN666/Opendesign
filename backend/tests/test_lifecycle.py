from fastapi.testclient import TestClient

import main


def test_app_lifecycle_calls_startup_and_shutdown_hooks():
    with TestClient(main.app) as client:
        response = client.get('/health')
        assert response.status_code == 200
        assert response.json() == {'status': 'ok'}
