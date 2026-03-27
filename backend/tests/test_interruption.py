from app.api.websocket import ExecutionController


def test_execution_controller_abort_flow():
    controller = ExecutionController()
    session_id = 'test-session'

    assert controller.is_abort_requested(session_id) is False
    assert controller.consume_abort(session_id) is False

    controller.request_abort(session_id)
    assert controller.is_abort_requested(session_id) is True
    assert controller.consume_abort(session_id) is True

    # consumed 后应清空
    assert controller.is_abort_requested(session_id) is False
    assert controller.consume_abort(session_id) is False
