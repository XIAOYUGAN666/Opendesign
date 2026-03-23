# 接口契约：LangGraph 与外部服务交互定义

## 1. Neo4j 规范知识库工具契约
**类型**: Python 函数工具 (基于 REST/Bolt 协议)
**函数签名**:
```python
def query_timber_code(parameter: str, conditions: dict) -> CodeQueryResult
```
**示例调用负载**:
```json
{
  "parameter": "bending_strength_design_value",
  "conditions": {
    "material": "TC13",
    "moisture_content": "<15%"
  }
}
```

## 2. RFEM MCP 服务端交互契约
**类型**: MCP 工具调用 (Model Context Protocol)
**公开给 Agent 的核心子工具 (Sub-tools)**:
1. `create_material(name: str)` - 创建材料
2. `create_section(name: str, material_id: int)` - 创建截面 (需关联材料 ID)
3. `create_node(x: float, y: float, z: float)` - 创建几何节点
4. `create_member(start_node: int, end_node: int, section_id: int)` - 创建梁/柱杆件
5. `apply_nodal_support(node_id: int, fixity: str)` - 施加节点支座约束
6. `apply_member_load(member_id: int, magnitude_z: float)` - 施加杆件荷载 (默认 Z 方向)
7. `run_analysis()` - 触发静力分析计算 -> 返回计算状态
8. `get_internal_forces(member_id: int)` - 获取杆件内力与变形 -> 返回最大弯矩 M、剪力 V、轴力 N 和挠度值。
