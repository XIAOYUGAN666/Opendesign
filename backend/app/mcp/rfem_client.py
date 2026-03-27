"""RFEM 客户端抽象层。

MVP 阶段先提供可测试的本地计算桩，后续可替换为真实 MCP 调用。
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any


@dataclass(slots=True)
class AnalysisResult:
    max_bending_moment_kn_m: float
    max_deflection_mm: float


class RFEMClient:
    """RFEM 分析客户端。

    当前实现为 deterministic stub：便于在无 RFEM 环境下验证工作流编排。
    """

    def __init__(self) -> None:
        self._connected = True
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
        return self._connected

    def reconnect(self) -> bool:
        self._connected = True
        return self._connected

    def model_checksum(self) -> str:
        payload = {
            'materials': self._materials,
            'sections': self._sections,
            'nodes': self._nodes,
            'members': self._members,
            'supports': self._supports,
            'member_loads': self._member_loads,
        }
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=True)
        return hashlib.sha256(raw.encode('utf-8')).hexdigest()

    def verify_checksum(self, expected_checksum: str) -> bool:
        current = self.model_checksum()
        if current != expected_checksum:
            raise RuntimeError('检测到模型被带外修改，校验和不一致')
        return True

    def _ensure_connection(self) -> None:
        if not self._connected:
            raise ConnectionError('RFEM 连接已断开，请先重连')

    def create_material(self, name: str) -> int:
        self._ensure_connection()
        self._material_seq += 1
        self._materials[self._material_seq] = {'name': name}
        return self._material_seq

    def create_section(self, name: str, material_id: int) -> int:
        self._ensure_connection()
        if material_id not in self._materials:
            raise ValueError('material_id 不存在')

        self._section_seq += 1
        self._sections[self._section_seq] = {
            'name': name,
            'material_id': material_id,
        }
        return self._section_seq

    def create_node(self, x: float, y: float, z: float) -> int:
        self._ensure_connection()
        self._node_seq += 1
        self._nodes[self._node_seq] = {'x': x, 'y': y, 'z': z}
        return self._node_seq

    def create_member(self, start_node: int, end_node: int, section_id: int) -> int:
        self._ensure_connection()
        if start_node not in self._nodes or end_node not in self._nodes:
            raise ValueError('节点不存在')
        if section_id not in self._sections:
            raise ValueError('section_id 不存在')

        self._member_seq += 1
        self._members[self._member_seq] = {
            'start_node': start_node,
            'end_node': end_node,
            'section_id': section_id,
        }
        return self._member_seq

    def apply_nodal_support(self, node_id: int, fixity: str) -> None:
        self._ensure_connection()
        if node_id not in self._nodes:
            raise ValueError('node_id 不存在')
        self._supports[node_id] = fixity

    def apply_member_load(self, member_id: int, magnitude_z: float) -> None:
        self._ensure_connection()
        if member_id not in self._members:
            raise ValueError('member_id 不存在')
        self._member_loads[member_id] = magnitude_z

    def run_analysis(self) -> bool:
        """执行一次全模型分析（桩实现）。"""
        self._ensure_connection()
        for member_id, member in self._members.items():
            load = abs(self._member_loads.get(member_id, 0.0))
            section_name = self._sections[member['section_id']]['name']
            width_mm, height_mm = _parse_section(section_name)

            span_m = _member_span(self._nodes[member['start_node']], self._nodes[member['end_node']])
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
            raise LookupError('该杆件暂无分析结果，请先 run_analysis()')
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
            raise ValueError('跨度和荷载必须大于 0')
        if section_width_mm <= 0 or section_height_mm <= 0:
            raise ValueError('截面尺寸必须大于 0')

        # 简支梁均布荷载最大弯矩: M = wL^2/8
        max_moment = load_kn_per_m * (span_m**2) / 8.0

        # 伪挠度模型：随 h^3 增大而迅速减小，用于模拟调参迭代收敛。
        stiffness_factor = (section_width_mm * (section_height_mm**3)) / 1_000_000.0
        max_deflection = (load_kn_per_m * (span_m**4) * 10.0) / max(stiffness_factor, 1.0)

        return AnalysisResult(
            max_bending_moment_kn_m=max_moment,
            max_deflection_mm=max_deflection,
        )


def _parse_section(section_name: str) -> tuple[float, float]:
    """解析简化截面名：如 RECT_120x300。"""
    if 'x' not in section_name:
        return 120.0, 300.0

    size = section_name.split('_')[-1]
    width_text, height_text = size.split('x', maxsplit=1)
    return float(width_text), float(height_text)


def _member_span(start: dict[str, float], end: dict[str, float]) -> float:
    dx = end['x'] - start['x']
    dy = end['y'] - start['y']
    dz = end['z'] - start['z']
    return (dx * dx + dy * dy + dz * dz) ** 0.5
