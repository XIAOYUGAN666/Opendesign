"""结构设计工作流节点实现。"""

from __future__ import annotations

from typing import TypedDict

from app.mcp.rfem_client import RFEMClient
from app.services.neo4j_service import query_timber_code, query_timber_code_with_branches


class DesignState(TypedDict, total=False):
    material_grade: str
    span_m: float
    load_kn_per_m: float
    section_width_mm: float
    section_height_mm: float
    iteration: int
    max_iterations: int
    bending_strength_mpa: float
    deflection_limit_mm: float
    max_bending_moment_kn_m: float
    max_deflection_mm: float
    bending_ratio: float
    deflection_ratio: float
    passed: bool
    status: str
    error: str
    steps: list[str]


class ReferenceState(TypedDict, total=False):
    parameter: str
    conditions: dict[str, str]
    status: str
    answer: str
    reference_code: str
    clause_number: str
    confidence_score: float
    branches: list[dict[str, str]]
    clarification_question: str


def _append_step(state: DesignState, message: str) -> DesignState:
    steps = list(state.get('steps', []))
    steps.append(message)
    state['steps'] = steps
    return state


def load_code_limits(state: DesignState) -> DesignState:
    """加载规范参数，不可用时使用保底默认值。"""
    material_grade = state.get('material_grade', 'TC13')

    try:
        code_strength = query_timber_code(
            parameter='bending_strength_design_value',
            conditions={'material_grade': material_grade},
        )
        bending_strength = float(code_strength.value)
    except Exception:
        bending_strength = 13.0

    span_m = state['span_m']
    deflection_limit = (span_m * 1000.0) / 250.0

    state['bending_strength_mpa'] = bending_strength
    state['deflection_limit_mm'] = deflection_limit
    state.setdefault('iteration', 0)
    state.setdefault('max_iterations', 5)
    state = _append_step(state, '已完成规范参数加载')
    return state


def run_rfem_analysis(state: DesignState) -> DesignState:
    """调用 RFEM 客户端执行一次结构分析。"""
    client = RFEMClient()
    try:
        result = client.analyze_beam(
            span_m=state['span_m'],
            load_kn_per_m=state['load_kn_per_m'],
            section_width_mm=state['section_width_mm'],
            section_height_mm=state['section_height_mm'],
        )
    except Exception as exc:
        state['error'] = str(exc)
        state['passed'] = False
        state['status'] = 'failed'
        state = _append_step(state, f'求解失败并中止：{exc}')
        return state

    state['max_bending_moment_kn_m'] = result.max_bending_moment_kn_m
    state['max_deflection_mm'] = result.max_deflection_mm
    state = _append_step(state, f"完成第 {state.get('iteration', 0)} 轮 RFEM 分析")
    return state


def check_design_limits(state: DesignState) -> DesignState:
    """按抗弯与挠度进行校核，判断是否需要迭代。"""
    if state.get('error'):
        state['passed'] = False
        state['status'] = 'failed'
        return state

    b = state['section_width_mm']
    h = state['section_height_mm']
    moment_kn_m = state['max_bending_moment_kn_m']

    section_modulus_mm3 = b * (h**2) / 6.0
    bending_stress_mpa = (moment_kn_m * 1_000_000.0) / max(section_modulus_mm3, 1.0)

    bending_ratio = bending_stress_mpa / max(state['bending_strength_mpa'], 0.01)
    deflection_ratio = state['max_deflection_mm'] / max(state['deflection_limit_mm'], 0.01)

    passed = bending_ratio <= 1.0 and deflection_ratio <= 1.0

    state['bending_ratio'] = bending_ratio
    state['deflection_ratio'] = deflection_ratio
    state['passed'] = passed

    if passed:
        state['status'] = 'passed'
        state = _append_step(state, '校核通过')
    else:
        state['status'] = 'retry'
        state = _append_step(state, '校核未通过，准备调参')

    return state


def iterate_section(state: DesignState) -> DesignState:
    """未通过时增大截面高度并进入下一轮。"""
    state['iteration'] = state.get('iteration', 0) + 1
    state['section_height_mm'] = round(state['section_height_mm'] * 1.15, 2)
    state = _append_step(state, f"已增大截面高度至 {state['section_height_mm']} mm")
    return state


def finalize_result(state: DesignState) -> DesignState:
    """收尾输出最终状态。"""
    if state.get('error'):
        state['status'] = 'failed'
        state = _append_step(state, f"流程中止：{state['error']}")
    elif state.get('passed'):
        state['status'] = 'passed'
    else:
        state['status'] = 'failed'
        state = _append_step(state, '达到迭代上限，仍未通过校核')
    return state


def decide_next_step(state: DesignState) -> str:
    """路由决策：继续迭代或结束。"""
    if state.get('error'):
        return 'finalize'

    if state.get('passed'):
        return 'finalize'

    if state.get('iteration', 0) < state.get('max_iterations', 5):
        return 'iterate'

    return 'finalize'


def build_reference_answer(state: ReferenceState) -> ReferenceState:
    """处理规范问答：缺条件时反问，条件充分时返回条文引证。"""
    parameter = state.get('parameter', '')
    conditions = state.get('conditions', {})

    response = query_timber_code_with_branches(parameter=parameter, conditions=conditions)

    if response.status != 'ok' or response.result is None:
        state['status'] = 'need_clarification'
        state['clarification_question'] = response.clarification_question or '请补充查询条件。'
        state['branches'] = [branch.conditions for branch in response.branches]
        return state

    result = response.result
    state['status'] = 'ok'
    state['answer'] = f"{result.parameter_name} = {result.value}{result.unit}"
    state['reference_code'] = result.reference_code
    state['clause_number'] = result.clause_number
    state['confidence_score'] = result.confidence_score
    state['branches'] = []
    return state
