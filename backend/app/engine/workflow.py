"""LangGraph 设计流程组装。"""

from __future__ import annotations

from langgraph.graph import END, StateGraph

from app.engine.nodes import (
    DesignState,
    check_design_limits,
    decide_next_step,
    finalize_result,
    iterate_section,
    load_code_limits,
    run_rfem_analysis,
)


def build_design_graph():
    """构建设计工作流图。"""
    graph = StateGraph(DesignState)

    graph.add_node('load_code_limits', load_code_limits)
    graph.add_node('run_rfem_analysis', run_rfem_analysis)
    graph.add_node('check_design_limits', check_design_limits)
    graph.add_node('iterate_section', iterate_section)
    graph.add_node('finalize_result', finalize_result)

    graph.set_entry_point('load_code_limits')
    graph.add_edge('load_code_limits', 'run_rfem_analysis')
    graph.add_edge('run_rfem_analysis', 'check_design_limits')

    graph.add_conditional_edges(
        'check_design_limits',
        decide_next_step,
        {
            'iterate': 'iterate_section',
            'finalize': 'finalize_result',
        },
    )

    graph.add_edge('iterate_section', 'run_rfem_analysis')
    graph.add_edge('finalize_result', END)

    return graph.compile()


def run_design_workflow(state: DesignState) -> DesignState:
    """运行一次完整设计流程。"""
    app = build_design_graph()
    result = app.invoke(state)
    return result
