"""Neo4j 规范查询服务。"""

from __future__ import annotations

from pydantic import BaseModel

from app.services.neo4j_config import get_neo4j_driver


class CodeQueryResult(BaseModel):
    parameter_name: str
    value: str | float | int
    unit: str = ''
    reference_code: str
    clause_number: str
    confidence_score: float = 1.0


class CodeQueryBranch(BaseModel):
    label: str
    conditions: dict[str, str]


class CodeQueryResponse(BaseModel):
    status: str
    result: CodeQueryResult | None = None
    branches: list[CodeQueryBranch] = []
    clarification_question: str | None = None


def query_timber_code(parameter: str, conditions: dict[str, str] | None = None) -> CodeQueryResult:
    """查询 GB50005 相关参数，返回规范值与条文引用信息。"""
    if not parameter.strip():
        raise ValueError('parameter 不能为空')

    driver = get_neo4j_driver(required=True)
    query_conditions = conditions or {}

    cypher = """
    MATCH (p:CodeParameter {parameter_name: $parameter})
    OPTIONAL MATCH (p)-[:HAS_CONDITION]->(c:Condition)
    WITH p, collect(c) AS conds
    WHERE all(key IN keys($conditions) WHERE any(c IN conds WHERE c.key = key AND toString(c.value) = toString($conditions[key])))
    RETURN
        p.parameter_name AS parameter_name,
        p.value AS value,
        coalesce(p.unit, '') AS unit,
        coalesce(p.reference_code, 'GB50005') AS reference_code,
        coalesce(p.clause_number, '') AS clause_number,
        coalesce(p.confidence_score, 1.0) AS confidence_score
    LIMIT 1
    """

    with driver.session() as session:
        record = session.run(
            cypher,
            parameter=parameter,
            conditions=query_conditions,
        ).single()

    if record is None:
        raise LookupError(f'未找到参数: {parameter}, conditions={query_conditions}')

    return CodeQueryResult(
        parameter_name=record['parameter_name'],
        value=record['value'],
        unit=record['unit'],
        reference_code=record['reference_code'],
        clause_number=record['clause_number'],
        confidence_score=float(record['confidence_score']),
    )


def query_timber_code_with_branches(
    parameter: str,
    conditions: dict[str, str] | None = None,
) -> CodeQueryResponse:
    """在条件不完整时返回分支选项，条件完整时返回单值结果。"""
    if not parameter.strip():
        raise ValueError('parameter 不能为空')

    query_conditions = conditions or {}

    # MVP 阶段把 material_type 作为最小必填条件，防止误导性单值回答。
    if 'material_type' not in query_conditions:
        return CodeQueryResponse(
            status='need_clarification',
            clarification_question='请补充构件类型：原木、方木或胶合木？',
            branches=[
                CodeQueryBranch(label='原木构件', conditions={'material_type': '原木'}),
                CodeQueryBranch(label='方木构件', conditions={'material_type': '方木'}),
                CodeQueryBranch(label='胶合木构件', conditions={'material_type': '胶合木'}),
            ],
        )

    result = query_timber_code(parameter=parameter, conditions=query_conditions)
    return CodeQueryResponse(status='ok', result=result)
