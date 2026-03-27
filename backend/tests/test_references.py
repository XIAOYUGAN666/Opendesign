from unittest.mock import MagicMock, patch

from app.engine.nodes import build_reference_answer
from app.services.neo4j_service import query_timber_code_with_branches


def test_query_timber_code_with_branches_needs_clarification():
    response = query_timber_code_with_branches(
        parameter='deflection_limit',
        conditions={},
    )

    assert response.status == 'need_clarification'
    assert response.clarification_question is not None
    assert len(response.branches) >= 2


@patch('app.services.neo4j_service.get_neo4j_driver')
def test_query_timber_code_with_branches_returns_reference(mock_get_driver: MagicMock):
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_result = MagicMock()

    mock_get_driver.return_value = mock_driver
    mock_driver.session.return_value.__enter__.return_value = mock_session
    mock_session.run.return_value = mock_result
    mock_result.single.return_value = {
        'parameter_name': 'deflection_limit',
        'value': 'L/250',
        'unit': '',
        'reference_code': 'GB50005-2017',
        'clause_number': '5.3.2',
        'confidence_score': 1.0,
    }

    response = query_timber_code_with_branches(
        parameter='deflection_limit',
        conditions={'material_type': '方木'},
    )

    assert response.status == 'ok'
    assert response.result is not None
    assert response.result.reference_code == 'GB50005-2017'
    assert response.result.clause_number == '5.3.2'


def test_build_reference_answer_branches():
    state = {
        'parameter': 'deflection_limit',
        'conditions': {},
    }

    result = build_reference_answer(state)

    assert result['status'] == 'need_clarification'
    assert 'clarification_question' in result
    assert len(result['branches']) >= 2
