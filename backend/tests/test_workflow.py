from app.engine.workflow import run_design_workflow


def test_workflow_converges_with_iteration():
    initial_state = {
        'material_grade': 'TC13',
        'span_m': 5.0,
        'load_kn_per_m': 8.0,
        'section_width_mm': 120.0,
        'section_height_mm': 280.0,
        'iteration': 0,
        'max_iterations': 5,
        'steps': [],
    }

    result = run_design_workflow(initial_state)

    assert result['status'] == 'passed'
    assert result['passed'] is True
    assert result['iteration'] >= 1
    assert result['bending_ratio'] <= 1.0
    assert result['deflection_ratio'] <= 1.0
    assert len(result['steps']) >= 3


def test_workflow_stops_at_iteration_limit():
    initial_state = {
        'material_grade': 'TC13',
        'span_m': 8.0,
        'load_kn_per_m': 12.0,
        'section_width_mm': 80.0,
        'section_height_mm': 140.0,
        'iteration': 0,
        'max_iterations': 1,
        'steps': [],
    }

    result = run_design_workflow(initial_state)

    assert result['status'] == 'failed'
    assert result['passed'] is False
    assert result['iteration'] == 1
    assert any('迭代上限' in step for step in result['steps'])


def test_workflow_stops_on_solver_error():
    initial_state = {
        'material_grade': 'TC13',
        'span_m': 5.0,
        'load_kn_per_m': 8.0,
        'section_width_mm': 120.0,
        'section_height_mm': 0.0,
        'iteration': 0,
        'max_iterations': 5,
        'steps': [],
    }

    result = run_design_workflow(initial_state)

    assert result['status'] == 'failed'
    assert result['passed'] is False
    assert 'error' in result
    assert any('求解失败并中止' in step for step in result['steps'])
