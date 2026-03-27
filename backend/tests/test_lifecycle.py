from unittest.mock import patch

from fastapi.testclient import TestClient

import main


def test_app_lifecycle_calls_startup_and_shutdown_hooks():
    with patch('main.initialize_neo4j_driver') as mock_init, patch('main.close_neo4j_driver') as mock_close:
        with TestClient(main.app) as client:
            response = client.get('/health')
            assert response.status_code == 200
            assert response.json() == {'status': 'ok'}

        mock_init.assert_called_once_with(required=False)
        mock_close.assert_called_once()
