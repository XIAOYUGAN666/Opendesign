from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.rfem.object_codec import decode_object
from app.integrations.dlubal.rfem_mcp_server.tools.lifecycle import WRITE

_NODE_CORE_FIELDS = {"no", "coordinate_1", "coordinate_2", "coordinate_3"}


def _merge_overrides(
    base: dict[str, Any],
    raw_overrides: dict[str, Any] | None,
    blocked: set[str],
) -> dict[str, Any]:
    result = dict(base)
    for key, value in dict(raw_overrides or {}).items():
        if key in blocked:
            raise ValueError(f"raw_overrides cannot override core field: {key}")
        result[key] = value
    return result


def build_node_payloads(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payloads: list[dict[str, Any]] = []
    for item in nodes:
        base = {
            "no": item["no"],
            "coordinate_1": item["x"],
            "coordinate_2": item.get("y", 0.0),
            "coordinate_3": item.get("z", 0.0),
        }
        payloads.append(_merge_overrides(base, item.get("raw_overrides"), _NODE_CORE_FIELDS))
    return payloads


def build_steel_i_beam_payloads(
    *,
    length_m: float,
    material_no: int,
    material_name: str,
    cross_section_no: int,
    cross_section_name: str,
    start_node_no: int,
    end_node_no: int,
    line_no: int,
    member_no: int,
) -> list[tuple[str, dict[str, Any]]]:
    if length_m <= 0:
        raise ValueError("length_m must be greater than 0.")
    object_numbers = [
        material_no,
        cross_section_no,
        start_node_no,
        end_node_no,
        line_no,
        member_no,
    ]
    if any(int(value) <= 0 for value in object_numbers):
        raise ValueError("RFEM object numbers must be positive integers.")
    if start_node_no == end_node_no:
        raise ValueError("start_node_no and end_node_no must be different.")
    if not str(material_name).strip():
        raise ValueError("material_name is required.")
    if not str(cross_section_name).strip():
        raise ValueError("cross_section_name is required.")

    nodes = build_node_payloads(
        [
            {"no": start_node_no, "x": 0.0, "y": 0.0, "z": 0.0},
            {"no": end_node_no, "x": float(length_m), "y": 0.0, "z": 0.0},
        ]
    )
    return [
        ("material", {"no": material_no, "name": material_name}),
        (
            "cross_section",
            {"no": cross_section_no, "name": cross_section_name, "material": material_no},
        ),
        ("node", nodes[0]),
        ("node", nodes[1]),
        ("line", {"no": line_no, "definition_nodes": [start_node_no, end_node_no]}),
        (
            "member",
            {
                "no": member_no,
                "line": line_no,
                "cross_section_start": cross_section_no,
            },
        ),
    ]


def _register_payload_tool(
    mcp,
    session,
    execution_lock,
    tool_name: str,
    pathname: str,
    payload_builder: Callable[[list[dict[str, Any]]], list[dict[str, Any]]],
) -> None:
    @mcp.tool(
        name=tool_name,
        description=f"Create RFEM objects for {tool_name}.",
        annotations=WRITE,
    )
    def create_payload_tool(items: list[dict[str, Any]]):
        try:
            payloads = payload_builder(items)
        except Exception as exc:
            return error_result(
                tool_name,
                f"{tool_name} 参数校验失败。",
                code="RFEM_SCHEMA_VALIDATION_FAILED",
                detail=str(exc),
            )
        release = None
        try:
            release = execution_lock.acquire(tool_name)
            app = session.get_active_app()
            for payload in payloads:
                app.create_object(decode_object(payload, pathname))
            return success_result(
                tool_name,
                f"{tool_name} 已创建 {len(payloads)} 个对象。",
                data={"created": [payload.get("no") for payload in payloads]},
                meta={"connector_id": "rfem", "risk_level": "high"},
            )
        except TimeoutError as exc:
            return error_result(tool_name, "RFEM 当前忙碌。", code="RFEM_BUSY", detail=str(exc))
        except Exception as exc:
            return error_result(
                tool_name,
                f"{tool_name} 执行失败。",
                code="RFEM_OPERATION_FAILED",
                detail=str(exc),
            )
        finally:
            if release is not None:
                release()


def register_modeling_tools(mcp, session, execution_lock) -> None:
    @mcp.tool(description="Create RFEM nodes from friendly x/y/z fields.", annotations=WRITE)
    def create_nodes(nodes: list[dict[str, Any]]):
        return _register_create_nodes(session, execution_lock, nodes)

    @mcp.tool(
        description=(
            "Create a simple straight steel I-beam model in one approved RFEM write: "
            "model, material, I-section, two nodes, one line, and one member."
        ),
        annotations=WRITE,
    )
    def create_steel_i_beam(
        model_name: str = "工字钢梁_1m",
        length_m: float = 1.0,
        material_name: str = "S235",
        cross_section_name: str = "IPE 200",
        material_no: int = 1,
        cross_section_no: int = 1,
        start_node_no: int = 1,
        end_node_no: int = 2,
        line_no: int = 1,
        member_no: int = 1,
    ):
        try:
            payloads = build_steel_i_beam_payloads(
                length_m=length_m,
                material_no=material_no,
                material_name=material_name,
                cross_section_no=cross_section_no,
                cross_section_name=cross_section_name,
                start_node_no=start_node_no,
                end_node_no=end_node_no,
                line_no=line_no,
                member_no=member_no,
            )
        except Exception as exc:
            return error_result(
                "create_steel_i_beam",
                "工字钢梁参数校验失败。",
                code="RFEM_SCHEMA_VALIDATION_FAILED",
                detail=str(exc),
            )

        release = None
        try:
            release = execution_lock.acquire("create_steel_i_beam")
            app = session.get_active_app()
            app.create_model(name=model_name)
            for pathname, payload in payloads:
                app.create_object(decode_object(payload, pathname))
            return success_result(
                "create_steel_i_beam",
                f"已创建 {length_m:g} m 工字钢梁模型 {model_name}。",
                data={
                    "model_name": model_name,
                    "length_m": length_m,
                    "created": {
                        "material": material_no,
                        "cross_section": cross_section_no,
                        "nodes": [start_node_no, end_node_no],
                        "line": line_no,
                        "member": member_no,
                    },
                },
                meta={"connector_id": "rfem", "risk_level": "high"},
            )
        except TimeoutError as exc:
            return error_result(
                "create_steel_i_beam",
                "RFEM 当前忙碌。",
                code="RFEM_BUSY",
                detail=str(exc),
            )
        except Exception as exc:
            return error_result(
                "create_steel_i_beam",
                "创建工字钢梁失败。",
                code="RFEM_OPERATION_FAILED",
                detail=str(exc),
            )
        finally:
            if release is not None:
                release()

    _register_payload_tool(
        mcp,
        session,
        execution_lock,
        "create_material",
        "material",
        lambda items: [
            _merge_overrides(
                {"no": item["no"], "name": item["name"]},
                item.get("raw_overrides"),
                {"no", "name"},
            )
            for item in items
        ],
    )
    _register_payload_tool(
        mcp,
        session,
        execution_lock,
        "create_cross_section",
        "cross_section",
        lambda items: [
            _merge_overrides(
                {"no": item["no"], "name": item["name"], "material": item["material_no"]},
                item.get("raw_overrides"),
                {"no", "name", "material"},
            )
            for item in items
        ],
    )
    _register_payload_tool(
        mcp,
        session,
        execution_lock,
        "create_lines",
        "line",
        lambda items: [
            _merge_overrides(
                {"no": item["no"], "definition_nodes": [item["start_node"], item["end_node"]]},
                item.get("raw_overrides"),
                {"no", "definition_nodes"},
            )
            for item in items
        ],
    )
    _register_payload_tool(
        mcp,
        session,
        execution_lock,
        "create_members",
        "member",
        lambda items: [
            _merge_overrides(
                {
                    "no": item["no"],
                    "line": item["line_no"],
                    "cross_section_start": item["cross_section_no"],
                },
                item.get("raw_overrides"),
                {"no", "line", "cross_section_start"},
            )
            for item in items
        ],
    )
    _register_payload_tool(
        mcp,
        session,
        execution_lock,
        "create_nodal_supports",
        "nodal_support",
        lambda items: [
            _merge_overrides(
                {"no": item["no"], "nodes": item["node_nos"]},
                item.get("raw_overrides"),
                {"no", "nodes"},
            )
            for item in items
        ],
    )
    _register_payload_tool(
        mcp,
        session,
        execution_lock,
        "create_static_analysis_settings",
        "static_analysis_settings",
        lambda items: [
            _merge_overrides(
                {"no": item["no"], "analysis_type": item["analysis_type"]},
                item.get("raw_overrides"),
                {"no", "analysis_type"},
            )
            for item in items
        ],
    )
    _register_payload_tool(
        mcp,
        session,
        execution_lock,
        "create_load_case",
        "load_case",
        lambda items: [
            _merge_overrides(
                {
                    "no": item["no"],
                    "name": item["name"],
                    "static_analysis_settings": item["static_analysis_settings_no"],
                    "to_solve": item.get("to_solve", True),
                },
                item.get("raw_overrides"),
                {"no", "name", "static_analysis_settings"},
            )
            for item in items
        ],
    )
    _register_payload_tool(
        mcp,
        session,
        execution_lock,
        "create_member_loads",
        "member_load",
        lambda items: [
            _merge_overrides(
                {
                    "no": item["no"],
                    "members": item["member_nos"],
                    "load_case": item["load_case_no"],
                    "load_type": item["load_type"],
                    "load_distribution": item["load_distribution"],
                    "load_direction": item["load_direction"],
                    "magnitude": item["magnitude"],
                },
                item.get("raw_overrides"),
                {
                    "no",
                    "members",
                    "load_case",
                    "load_type",
                    "load_distribution",
                    "load_direction",
                    "magnitude",
                },
            )
            for item in items
        ],
    )


def _register_create_nodes(session, execution_lock, nodes: list[dict[str, Any]]):
    try:
        payloads = build_node_payloads(nodes)
    except Exception as exc:
        return error_result(
            "create_nodes",
            "节点参数校验失败。",
            code="RFEM_SCHEMA_VALIDATION_FAILED",
            detail=str(exc),
        )
    release = None
    try:
        release = execution_lock.acquire("create_nodes")
        app = session.get_active_app()
        for payload in payloads:
            app.create_object(decode_object(payload, "node"))
        return success_result(
            "create_nodes",
            f"已创建 {len(payloads)} 个 RFEM 节点。",
            data={"created": [item["no"] for item in payloads]},
            meta={"connector_id": "rfem", "risk_level": "high"},
        )
    except TimeoutError as exc:
        return error_result("create_nodes", "RFEM 当前忙碌。", code="RFEM_BUSY", detail=str(exc))
    except Exception as exc:
        return error_result(
            "create_nodes",
            "创建 RFEM 节点失败。",
            code="RFEM_OPERATION_FAILED",
            detail=str(exc),
        )
    finally:
        if release is not None:
            release()
