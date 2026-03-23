# Phase 1: Core Data Models & Entities

## 1. 对话层实体 (Conversation Mappings)

### ChatSession
- `session_id` (UUID)
- `title` (String)
- `created_at` / `updated_at`
- `active_rfem_model_id` (String, nullable) - 若当前会话正绑定着一个有限元模型

### Message
- `id` (UUID)
- `session_id` (UUID - FK)
- `role` (Enum: user, assistant, system, tool)
- `content` (String/JSON)
- `reasoning_steps` (Array) - 用于前端 Step Tracker 展示

## 2. 工程与知识层实体 (Domain Models)

### DesignTaskParameter (设计输入契约)
- `component_type` (Enum: BEAM, COLUMN)
- `material_grade` (String, e.g., "TC13")
- `span_length_m` (Float)
- `load_uniform_kn_m` (Float, 可选多组)

### CodeQueryResult (规范查询结果)
- `parameter_name` (String)
- `value` (Float/String)
- `unit` (String)
- `reference_code` (String, e.g., "GB50005-2017")
- `clause_number` (String, e.g., "4.2.1")
- `confidence_score` (Float)

### StructuralCheckReport (单一迭代校核报告)
- `iteration_index` (Int)
- `section_dimensions` (String)
- `max_bending_moment` (Float)
- `bending_capacity` (Float)
- `bending_ratio` (Float, <1.0 为合规)
- `max_deflection` (Float)
- `deflection_limit` (Float)
- `is_passed` (Boolean)
