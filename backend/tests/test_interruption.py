from app.api.websocket import ExecutionController


def test_execution_controller_abort_flow():
    controller = ExecutionController()
    session_id = 'test-session'

    assert controller.consume_abort(session_id) is False

    controller.request_abort(session_id)
    assert controller.consume_abort(session_id) is True

    # consumed 后应清空
    assert controller.consume_abort(session_id) is False
