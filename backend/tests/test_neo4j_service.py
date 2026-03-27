from unittest.mock import MagicMock, patch

import pytest

from app.services.neo4j_service import CodeQueryResult, query_timber_code


@patch('app.services.neo4j_service.get_neo4j_driver')
def test_query_timber_code_success(mock_get_driver: MagicMock):
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_result = MagicMock()

    mock_get_driver.return_value = mock_driver
    mock_driver.session.return_value.__enter__.return_value = mock_session
    mock_session.run.return_value = mock_result
    mock_result.single.return_value = {
        'parameter_name': 'bending_strength_design_value',
        'value': 13.0,
        'unit': 'MPa',
        'reference_code': 'GB50005-2017',
        'clause_number': '5.2.2',
        'confidence_score': 1.0,
    }

    result = query_timber_code(
        parameter='bending_strength_design_value',
        conditions={'material': 'TC13'},
    )

    assert isinstance(result, CodeQueryResult)
    assert result.parameter_name == 'bending_strength_design_value'
    assert result.value == 13.0
    assert result.reference_code == 'GB50005-2017'


@patch('app.services.neo4j_service.get_neo4j_driver')
def test_query_timber_code_not_found(mock_get_driver: MagicMock):
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_result = MagicMock()

    mock_get_driver.return_value = mock_driver
    mock_driver.session.return_value.__enter__.return_value = mock_session
    mock_session.run.return_value = mock_result
    mock_result.single.return_value = None

    with pytest.raises(LookupError):
        query_timber_code('deflection_limit', {'material': 'unknown'})


@patch('app.services.neo4j_service.get_neo4j_driver')
def test_query_timber_code_empty_parameter(mock_get_driver: MagicMock):
    with pytest.raises(ValueError):
        query_timber_code('   ')

    mock_get_driver.assert_not_called()
