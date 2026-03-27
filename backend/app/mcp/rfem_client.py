"""RFEM 客户端抽象层。

默认使用 Dlubal RFEM MCP Server（Streamable HTTP）进行真实调用。
可通过环境变量 RFEM_MCP_MODE 在 real/auto/stub 之间切换。
"""

from __future__ import annotations

import anyio
from dataclasses import dataclass
import hashlib
import json
import os
from typing import Any, cast

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.types import CallToolResult, ListToolsResult, TextContent


@dataclass(slots=True)
class AnalysisResult:
    max_bending_moment_kn_m: float
    max_deflection_mm: float


class RFEMClient:
    """RFEM 分析客户端。

    默认模式(real)：通过 MCP Server 真实调用 RFEM。
    自动模式(auto)：优先 MCP，失败时回退到本地桩计算。
    桩模式(stub)：仅使用本地桩计算。
    """

    def __init__(self) -> None:
        self._connected = True
        self._mcp_ready = False
        self._mcp_reachable = False
        self._tool_cache: list[str] = []

        self._mode = os.getenv("RFEM_MCP_MODE", "real").strip().lower()
        self._mcp_url = os.getenv("RFEM_MCP_URL", "http://127.0.0.1:8000/mcp").strip()
        self._analyze_tool = os.getenv("RFEM_MCP_ANALYZE_TOOL", "").strip()

        self._materials: dict[int, dict[str, Any]] = {}
        self._sections: dict[int, dict[str, Any]] = {}
        self._nodes: dict[int, dict[str, float]] = {}
        self._members: dict[int, dict[str, Any]] = {}
        self._supports: dict[int, str] = {}
        self._member_loads: dict[int, float] = {}

        self._material_seq = 0
        self._section_seq = 0
        self._node_seq = 0
        self._member_seq = 0
        self._last_analysis: dict[int, AnalysisResult] = {}

    def disconnect(self) -> None:
        self._connected = False

    def heartbeat(self) -> bool:
        if not self._connected:
            return False
        if self._is_stub_mode():
            return True

        try:
            self._ensure_mcp_ready()
            return True
        except Exception:
            return False

    def reconnect(self) -> bool:
        self._connected = True
        self._mcp_ready = False
        return self.heartbeat() if not self._is_stub_mode() else True

    def model_checksum(self) -> str:
        payload = {
            "materials": self._materials,
            "sections": self._sections,
            "nodes": self._nodes,
            "members": self._members,
            "supports": self._supports,
            "member_loads": self._member_loads,
        }
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def verify_checksum(self, expected_checksum: str) -> bool:
        current = self.model_checksum()
        if current != expected_checksum:
            raise RuntimeError("检测到模型被带外修改，校验和不一致")
        return True

    def _ensure_connection(self) -> None:
        if not self._connected:
            raise ConnectionError("RFEM 连接已断开，请先重连")

    def _is_stub_mode(self) -> bool:
        return self._mode == "stub"

    def _is_auto_mode(self) -> bool:
        return self._mode == "auto"

    def _run_async(self, func):
        return anyio.run(func)

    async def _list_tools_async(self) -> ListToolsResult:
        async with streamablehttp_client(self._mcp_url) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                return await session.list_tools()

    async def _call_tool_async(self, tool_name: str, arguments: dict[str, Any]) -> CallToolResult:
        async with streamablehttp_client(self._mcp_url) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                return await session.call_tool(name=tool_name, arguments=arguments)

    def _extract_text(self, result: CallToolResult) -> str:
        chunks: list[str] = []
        for item in result.content:
            if isinstance(item, TextContent):
                chunks.append(item.text)
                continue

            maybe_text = getattr(item, "text", None)
            if isinstance(maybe_text, str):
                chunks.append(maybe_text)

        return "\n".join(chunks).strip()

    def _normalize_analysis_payload(self, payload: dict[str, Any]) -> AnalysisResult:
        moment_keys = (
            "max_bending_moment_kn_m",
            "max_moment_kn_m",
            "max_bending_moment",
            "Mmax",
        )
        deflection_keys = (
            "max_deflection_mm",
            "max_displacement_mm",
            "max_deflection",
            "wmax_mm",
            "wmax",
        )

        moment = None
        deflection = None

        for key in moment_keys:
            if key in payload:
                moment = float(payload[key])
                break
        for key in deflection_keys:
            if key in payload:
                deflection = float(payload[key])
                break

        if moment is None or deflection is None:
            raise RuntimeError(f"MCP 返回缺少关键字段: {payload}")

        return AnalysisResult(
            max_bending_moment_kn_m=moment,
            max_deflection_mm=deflection,
        )

    def _discover_analyze_tool(self, available_tools: list[str]) -> str:
        if self._analyze_tool:
            return self._analyze_tool

        preferred = [
            "analyze_beam",
            "rfem_analyze_beam",
            "run_beam_analysis",
            "run_analysis",
            "calculate_beam_internal_forces",
        ]
        for name in preferred:
            if name in available_tools:
                return name

        for tool in available_tools:
            lower = tool.lower()
            if "beam" in lower and ("analy" in lower or "force" in lower):
                return tool

        raise RuntimeError(
            "未发现可用的梁分析 MCP 工具，请设置 RFEM_MCP_ANALYZE_TOOL 指向正确工具名。"
            f"可用工具: {available_tools}"
        )

    def _ensure_mcp_ready(self) -> None:
        if self._mcp_ready:
            return

        tools_result = self._run_async(self._list_tools_async)
        self._tool_cache = [tool.name for tool in tools_result.tools]
        self._mcp_reachable = True
        if not self._analyze_tool:
            try:
                self._analyze_tool = self._discover_analyze_tool(self._tool_cache)
            except Exception:
                # 允许连接成功但暂未发现分析工具；分析阶段再报错。
                self._analyze_tool = ""
        self._mcp_ready = True

    def _call_mcp_analysis(
        self,
        *,
        span_m: float,
        load_kn_per_m: float,
        section_width_mm: float,
        section_height_mm: float,
    ) -> AnalysisResult:
        self._ensure_mcp_ready()
        if not self._analyze_tool:
            raise RuntimeError(
                "MCP 已连接，但未发现可用的梁分析工具。"
                "请先启动 RFEM API gRPC 服务，并通过 RFEM_MCP_ANALYZE_TOOL 指定分析工具名。"
                f" 当前工具列表: {self._tool_cache}"
            )

        args_candidates = [
            {
                "span_m": span_m,
                "load_kn_per_m": load_kn_per_m,
                "section_width_mm": section_width_mm,
                "section_height_mm": section_height_mm,
            },
            {
                "span": span_m,
                "uniform_load_kn_per_m": load_kn_per_m,
                "width_mm": section_width_mm,
                "height_mm": section_height_mm,
            },
            {
                "span": span_m,
                "uniform_load": load_kn_per_m,
                "section": {
                    "width_mm": section_width_mm,
                    "height_mm": section_height_mm,
                },
            },
        ]

        last_error: Exception | None = None
        for args in args_candidates:
            try:
                result = self._run_async(
                    lambda: self._call_tool_async(self._analyze_tool, cast(dict[str, Any], args))
                )

                if result.structuredContent:
                    structured = cast(dict[str, Any], result.structuredContent)
                    return self._normalize_analysis_payload(structured)

                text = self._extract_text(result)
                if text:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        return self._normalize_analysis_payload(parsed)

                raise RuntimeError(f"MCP 工具返回不可解析: {result}")
            except Exception as exc:
                last_error = exc

        raise RuntimeError(f"MCP 分析调用失败: {last_error}")

    def _stub_analyze_beam(
        self,
        *,
        span_m: float,
        load_kn_per_m: float,
        section_width_mm: float,
        section_height_mm: float,
    ) -> AnalysisResult:
        max_moment = load_kn_per_m * (span_m**2) / 8.0
        stiffness_factor = (section_width_mm * (section_height_mm**3)) / 1_000_000.0
        max_deflection = (load_kn_per_m * (span_m**4) * 10.0) / max(stiffness_factor, 1.0)

        return AnalysisResult(
            max_bending_moment_kn_m=max_moment,
            max_deflection_mm=max_deflection,
        )

    def create_material(self, name: str) -> int:
        self._ensure_connection()
        self._material_seq += 1
        self._materials[self._material_seq] = {"name": name}
        return self._material_seq

    def create_section(self, name: str, material_id: int) -> int:
        self._ensure_connection()
        if material_id not in self._materials:
            raise ValueError("material_id 不存在")

        self._section_seq += 1
        self._sections[self._section_seq] = {
            "name": name,
            "material_id": material_id,
        }
        return self._section_seq

    def create_node(self, x: float, y: float, z: float) -> int:
        self._ensure_connection()
        self._node_seq += 1
        self._nodes[self._node_seq] = {"x": x, "y": y, "z": z}
        return self._node_seq

    def create_member(self, start_node: int, end_node: int, section_id: int) -> int:
        self._ensure_connection()
        if start_node not in self._nodes or end_node not in self._nodes:
            raise ValueError("节点不存在")
        if section_id not in self._sections:
            raise ValueError("section_id 不存在")

        self._member_seq += 1
        self._members[self._member_seq] = {
            "start_node": start_node,
            "end_node": end_node,
            "section_id": section_id,
        }
        return self._member_seq

    def apply_nodal_support(self, node_id: int, fixity: str) -> None:
        self._ensure_connection()
        if node_id not in self._nodes:
            raise ValueError("node_id 不存在")
        self._supports[node_id] = fixity

    def apply_member_load(self, member_id: int, magnitude_z: float) -> None:
        self._ensure_connection()
        if member_id not in self._members:
            raise ValueError("member_id 不存在")
        self._member_loads[member_id] = magnitude_z

    def run_analysis(self) -> bool:
        self._ensure_connection()
        for member_id, member in self._members.items():
            load = abs(self._member_loads.get(member_id, 0.0))
            section_name = self._sections[member["section_id"]]["name"]
            width_mm, height_mm = _parse_section(section_name)

            span_m = _member_span(self._nodes[member["start_node"]], self._nodes[member["end_node"]])
            self._last_analysis[member_id] = self.analyze_beam(
                span_m=span_m,
                load_kn_per_m=load,
                section_width_mm=width_mm,
                section_height_mm=height_mm,
            )
        return True

    def get_internal_forces(self, member_id: int) -> AnalysisResult:
        self._ensure_connection()
        result = self._last_analysis.get(member_id)
        if result is None:
            raise LookupError("该杆件暂无分析结果，请先 run_analysis()")
        return result

    def analyze_beam(
        self,
        *,
        span_m: float,
        load_kn_per_m: float,
        section_width_mm: float,
        section_height_mm: float,
    ) -> AnalysisResult:
        self._ensure_connection()
        if span_m <= 0 or load_kn_per_m <= 0:
            raise ValueError("跨度和荷载必须大于 0")
        if section_width_mm <= 0 or section_height_mm <= 0:
            raise ValueError("截面尺寸必须大于 0")

        if self._is_stub_mode():
            return self._stub_analyze_beam(
                span_m=span_m,
                load_kn_per_m=load_kn_per_m,
                section_width_mm=section_width_mm,
                section_height_mm=section_height_mm,
            )

        try:
            return self._call_mcp_analysis(
                span_m=span_m,
                load_kn_per_m=load_kn_per_m,
                section_width_mm=section_width_mm,
                section_height_mm=section_height_mm,
            )
        except Exception:
            if self._is_auto_mode():
                return self._stub_analyze_beam(
                    span_m=span_m,
                    load_kn_per_m=load_kn_per_m,
                    section_width_mm=section_width_mm,
                    section_height_mm=section_height_mm,
                )
            raise


def _parse_section(section_name: str) -> tuple[float, float]:
    if "x" not in section_name:
        return 120.0, 300.0

    size = section_name.split("_")[-1]
    width_text, height_text = size.split("x", maxsplit=1)
    return float(width_text), float(height_text)


def _member_span(start: dict[str, float], end: dict[str, float]) -> float:
    dx = end["x"] - start["x"]
    dy = end["y"] - start["y"]
    dz = end["z"] - start["z"]
    return (dx * dx + dy * dy + dz * dz) ** 0.5
