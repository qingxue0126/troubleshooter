# PLAN — 智能告警排查系统 Troubleshooter 面试演示版

> 文档版本：Phase 1 Rev.2 | 2026-07-10

## 1. 需求理解摘要

### 1.1 项目定位

基于得物 Troubleshooter 实习经历与技术文章，实现一个**工程化面试演示项目**：

- 展示 LLM Agent 告警排查完整链路
- 与简历描述**口径一致**，不伪造生产系统
- 可本地 / Docker 运行，含 Mock 数据与自动化测试
- 区分「原业务背景指标」与「本地实测指标」

### 1.2 核心能力

| 能力域 | 要求 |
|-------|------|
| 告警接入 | REST API **同步**接收模拟告警，参数校验，生成 `investigation_id` |
| 环境标准化 | YAML 别名映射，禁止 LLM 猜环境 |
| 知识检索 | Redis 缓存 → MySQL 指纹精确匹配 → BM25+Milvus 混合检索 |
| 策略路由 | 12 类告警 YAML + `generic_fallback.yaml` |
| Agent 排查 | Supervisor 两阶段（plan → review）+ 受约束 ReAct + 5 只读 Tool |
| 并行/隔离 | 第一轮 Tool 并行；单 Tool 超时/失败不令任务 FAILED |
| 报告生成 | Pydantic `InvestigationReport` → 确定性 Markdown Renderer |
| 质量保障 | 格式校验（max 1）+ 规则校验 + LLM Validation（max 2） |
| 可观测性 | 全链路 timeline + 完整状态机，无 CoT 泄露 |
| 安全 | 策略白名单 + SecurityPolicy + 只读 + 脱敏 |

### 1.3 架构边界（硬性）

```
✅ SupervisorAgent（plan_investigation + review_first_round_results）
✅ ConclusionValidationAgent（规则校验 + LLM 语义校验）
✅ QueryLogsTool / QueryMetricsTool / QueryTraceTool
✅ QueryEndpointErrorsTool / HistoricalCaseSearchTool
❌ LogAnalysisAgent / MetricsAnalysisAgent / TraceAnalysisAgent（仅 README 展望）
❌ 写操作 Tool / 自动回滚 / Celery / Kafka / 异步 Worker
```

### 1.4 完整业务流程

```text
接收告警
→ 参数校验
→ 环境标准化
→ 生成指纹
→ 精确匹配历史案例（Redis → MySQL）
→ 未命中时混合检索（BM25 + Milvus）
→ 加载告警策略（未知类型走 generic_fallback）
→ Supervisor 制定第一轮排查计划（plan_investigation）
→ 并行执行日志、指标等第一轮 Tool
→ Supervisor 审查第一轮结果（review_first_round_results）
→ 按需补查 Trace、EndpointErrors 或其他白名单 Tool
→ 聚合证据
→ 生成结构化报告（InvestigationReport）
→ Pydantic 格式校验 + 确定性渲染
→ 规则程序校验 + LLM 内容校验
→ 有限重试（format ≤1, content ≤2）
→ 持久化
→ 返回结果
```

**精确匹配命中后仍必须执行当前告警的实时查询**；历史案例不得替代实时证据。

---

## 2. 简历描述 — 代码模块 — 测试用例 映射表

| # | 简历/文章描述 | 代码模块 | 测试用例 |
|---|-------------|---------|---------|
| 1 | ReAct Agent + 动态策略 | `agents/supervisor.py`, `strategies/loader.py`, `workflows/nodes.py` | `test_strategy_loaded_by_alert_type`, `test_supervisor_plans_before_tool_execution`, `test_llm_cannot_call_tool_outside_strategy_whitelist` |
| 2 | 日志/指标/Trace 工具，10+ 告警 | `tools/*.py`, `configs/strategies/*.yaml` | `test_all_12_strategies_routable`, `test_unknown_alert_type_uses_fallback_strategy`, `test_demo_scenarios_e2e` |
| 3 | 并行无依赖查询 | `tools/executor.py`, `workflows/nodes.py::execute_parallel_tools` | `test_parallel_faster_than_serial`, `test_supervisor_reviews_first_round_before_trace` |
| 4 | 超时隔离、失败降级 | `tools/executor.py`, `core/execution_policy.py`, `providers/*` | `test_tool_timeout_continues_flow`, `test_tool_exception_continues_flow`, `test_provider_timeout_configured`, `test_tool_timeout_does_not_mark_investigation_failed`, `test_tool_exception_does_not_mark_investigation_failed` |
| 5 | 格式校验 + 验收 + 有限重试 | `validation/format_validator.py`, `validation/evidence_validator.py`, `agents/validator.py` | `test_format_retry_has_upper_bound`, `test_content_retry_max_2`, `test_exhausted_marks_human_review` |
| 6 | 指纹精确匹配 + 混合检索 | `rag/fingerprint.py`, `rag/hybrid_retriever.py`, `repositories/case_repository.py` | `test_fingerprint_stable`, `test_exact_match_hit`, `test_hybrid_search_on_miss`, `test_rrf_dedup`, `test_exact_case_does_not_replace_realtime_evidence` |
| 7 | Recall@5（原项目背景） | `scripts/evaluate_retrieval.py` | `test_retrieval_metrics_computed` |
| 8 | endpoint="/" 拒绝 | `tools/endpoint_errors.py`, `core/security.py` | `test_endpoint_root_rejected`, `test_endpoint_empty_rejected` |
| 9 | 环境别名映射 | `core/config.py`, `configs/environments.yaml` | `test_env_alias_exact`, `test_env_case_insensitive`, `test_env_unknown` |
| 10 | 只读 + 人工确认 | `tools/base.py`, `core/security.py` | `test_no_write_tools`, `test_report_requires_human_confirm` |
| 11 | 历史案例不作实时证据 | `domain/evidence.py`, `validation/evidence_validator.py`, `agents/validator.py` | `test_historical_evidence_not_reported_as_realtime`, `test_history_not_posed_as_live_evidence` |
| 12 | 证据可追溯 | `domain/evidence.py`, `workflows/nodes.py::aggregate_evidence` | `test_report_evidence_ids_are_traceable`, `test_evidence_traceable_to_tool_result` |
| 13 | timeline 可观测 | `observability/progress_tracker.py`, `repositories/progress_repository.py` | `test_timeline_events_recorded`, `test_api_timeline_e2e` |
| 14 | 中位 4.4min（原项目） | — | README 背景引用 |
| 15 | 四演示场景 | `demo_data/*`, `providers/mock/*` | `test_scenario_gateway_timeout`, `test_scenario_oom`, `test_scenario_rt_spike`, `test_scenario_error_rate` |

---

## 3. 项目目录结构

```
troubleshooter/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── alerts.py
│   │   ├── investigations.py
│   │   ├── cases.py
│   │   └── health.py
│   ├── core/
│   │   ├── config.py
│   │   ├── execution_policy.py      # ExecutionPolicy
│   │   ├── logging.py
│   │   ├── exceptions.py
│   │   └── security.py              # SecurityPolicy
│   ├── domain/
│   │   ├── alert.py
│   │   ├── evidence.py
│   │   ├── investigation.py
│   │   ├── tool_result.py
│   │   ├── report.py
│   │   ├── strategy.py              # InvestigationStrategy, InvestigationPlan, ToolCall
│   │   └── validation.py            # ValidationContext, ValidationResult, ValidationIssue
│   ├── agents/
│   │   ├── supervisor.py
│   │   ├── validator.py
│   │   ├── prompts.py
│   │   └── llm_client.py
│   ├── workflows/
│   │   ├── investigation_graph.py
│   │   ├── state.py
│   │   └── nodes.py
│   ├── tools/
│   │   ├── base.py
│   │   ├── executor.py
│   │   ├── logs.py
│   │   ├── metrics.py
│   │   ├── trace.py
│   │   ├── endpoint_errors.py
│   │   └── historical_cases.py
│   ├── providers/
│   │   ├── log_provider.py
│   │   ├── metric_provider.py
│   │   ├── trace_provider.py
│   │   └── mock/
│   ├── rag/
│   ├── validation/
│   │   ├── format_validator.py
│   │   ├── evidence_validator.py    # 规则程序校验
│   │   └── retry_policy.py
│   ├── strategies/
│   │   └── loader.py
│   ├── repositories/
│   └── observability/
├── configs/
│   ├── environments.yaml
│   └── strategies/
│       ├── interface_timeout.yaml
│       ├── ... (12 类)
│       └── generic_fallback.yaml    # 未知 alert_type 兜底
├── scripts/
├── tests/
├── demo_data/
├── migrations/
├── PLAN.md · ARCHITECTURE.md · ASSUMPTIONS.md · README.md
└── ...
```

---

## 4. 数据模型

### 4.1 AlertEvent

```python
class AlertEvent(BaseModel):
    event_id: str
    service_name: str
    alert_type: str
    severity: str
    environment: str
    endpoint: str | None = None
    trace_id: str | None = None
    error_message: str
    occurred_at: datetime
    labels: dict[str, str] = {}
```

### 4.2 ToolResult

```python
class ToolStatus(str, Enum):
    SUCCESS = "SUCCESS"
    TIMEOUT = "TIMEOUT"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"

class ToolResult(BaseModel):
    tool_name: str
    status: ToolStatus
    message: str
    data: dict | list | None = None
    started_at: datetime
    finished_at: datetime
    duration_ms: int
    evidence_ids: list[str] = []
```

### 4.3 Evidence

```python
class EvidenceSource(str, Enum):
    LOG = "LOG"
    METRIC = "METRIC"
    TRACE = "TRACE"
    HISTORY = "HISTORY"

class EvidenceType(str, Enum):
    REALTIME = "REALTIME"        # 日志、指标、Trace 当前观测
    HISTORICAL = "HISTORICAL"    # 历史案例检索结果
    DERIVED = "DERIVED"          # 由多条证据推导出的判断

class Evidence(BaseModel):
    evidence_id: str
    source: EvidenceSource
    evidence_type: EvidenceType
    summary: str
    raw_reference: str | None = None   # 查询条件 / demo_data 路径 / case_id
    observed_at: datetime | None = None
    confidence: float
    metadata: dict[str, Any] = {}
```

**约定**：
- 日志、指标、Trace → `evidence_type=REALTIME`
- 历史案例 → `source=HISTORY`, `evidence_type=HISTORICAL`
- Supervisor 综合推断 → `evidence_type=DERIVED`（可选，用于中间结论）

### 4.4 InvestigationState

```python
class InvestigationState(TypedDict):
    alert: AlertEvent

    normalized_environment: str | None
    fingerprint: str | None

    exact_case: HistoricalCase | None
    retrieved_cases: list[HistoricalCase]
    case_match_type: Literal["EXACT", "HYBRID", "NONE"]

    matched_strategy: InvestigationStrategy | None
    investigation_plan: InvestigationPlan | None

    planned_tool_calls: list[ToolCall]
    executed_tool_names: list[str]
    tool_results: list[ToolResult]
    evidences: list[Evidence]

    draft_report: InvestigationReport | None
    rendered_report: str | None

    format_validation_result: ValidationResult | None
    content_validation_result: ValidationResult | None
    validation_feedback: list[ValidationIssue]

    format_retry_count: int
    content_retry_count: int

    status: InvestigationStatus
    requires_human_review: bool

    started_at: datetime
    finished_at: datetime | None
    timeline: list[TimelineEvent]
```

**已删除**单一 `retry_count` 字段。

### 4.5 InvestigationStatus（状态机）

```python
class InvestigationStatus(str, Enum):
    RECEIVED = "RECEIVED"
    VALIDATING = "VALIDATING"
    NORMALIZING = "NORMALIZING"
    SEARCHING_CASES = "SEARCHING_CASES"
    PLANNING = "PLANNING"
    QUERYING_TOOLS = "QUERYING_TOOLS"
    REVIEWING_RESULTS = "REVIEWING_RESULTS"
    AGGREGATING = "AGGREGATING"
    GENERATING_REPORT = "GENERATING_REPORT"
    VALIDATING_REPORT = "VALIDATING_REPORT"
    RETRYING = "RETRYING"
    COMPLETED = "COMPLETED"      # 终态：校验通过
    EXHAUSTED = "EXHAUSTED"      # 终态：内容重试耗尽，返回最优结果
    FAILED = "FAILED"            # 终态：输入/配置/系统不可恢复错误
```

状态转换表见 [ARCHITECTURE.md §6](./ARCHITECTURE.md)。

### 4.6 InvestigationReport

```python
class InvestigationReport(BaseModel):
    phenomenon: str
    investigation_path: str
    metric_data: str | list[MetricRow]   # 结构化优先，渲染时转 Markdown 表格
    key_evidence: list[str]              # evidence_id 列表
    root_cause: str
    impact_scope: str
    urgency: str
    confidence: str                      # 高 / 中 / 低
    remediation: list[str]
    conclusion: str
    requires_human_confirmation: bool = True
```

生成链路：`LLM/Mock → InvestigationReport (Pydantic v2) → MarkdownRenderer → rendered_report`

### 4.7 ValidationContext / ValidationIssue

```python
class ValidationContext(BaseModel):
    alert: AlertEvent
    report: InvestigationReport
    tool_results: list[ToolResult]
    evidences: list[Evidence]
    historical_cases: list[HistoricalCase]

class ValidationResult(BaseModel):
    passed: bool
    issues: list[ValidationIssue] = []

class ValidationIssue(BaseModel):
    error_code: str
    field: str
    reason: str
    correction_instruction: str
    layer: Literal["FORMAT", "RULE", "LLM"]
```

### 4.8 InvestigationPlan / ToolCall

```python
class ToolCall(BaseModel):
    tool_name: str                       # 必须在策略 allowed_tools 白名单内
    parameters: dict[str, Any]
    round: Literal["FIRST", "SUPPLEMENTARY"]

class InvestigationPlan(BaseModel):
    round_one_tools: list[ToolCall]
    rationale: str                       # 简短决策说明，非 CoT
    keywords: list[str] = []
    metrics: list[str] = []
```

### 4.9 ExecutionPolicy

```python
class ExecutionPolicy(BaseModel):
    max_parallel_tools: int = 4
    per_tool_timeout_seconds: float = 5.0
    total_investigation_timeout_seconds: float = 30.0
    max_trace_queries: int = 5
    max_format_retries: int = 1
    max_content_retries: int = 2
```

### 4.10 HistoricalCase

```python
class HistoricalCase(BaseModel):
    case_id: str
    service_name: str
    alert_type: str
    fingerprint: str
    symptom: str
    error_pattern: str
    metric_features: str
    root_cause: str           # 仅作参考，不得直接作为当前根因
    resolution: str
    source_document: str
    retrieval_score: float = 0.0
```

---

## 5. LangGraph 流程

见 [ARCHITECTURE.md §3](./ARCHITECTURE.md) 完整 Mermaid 图。

**Supervisor 两节点**：

| 节点 | 输入 | 输出 |
|-----|------|------|
| `plan_investigation` | alert, strategy, exact_case, retrieved_cases | `investigation_plan`, `planned_tool_calls`（第一轮） |
| `review_first_round_results` | tool_results, plan | 补充 Tool 决策（Trace / EndpointErrors / 其他白名单 Tool） |

**格式/内容重试**（无无限循环）：

| 阶段 | 计数器 | 上限 | 超限行为 |
|-----|--------|------|---------|
| 格式校验 | `format_retry_count` | 1 | `deterministic_reformat` 或模板强制填充 → 标记 `format_degraded` → 继续内容校验 |
| 内容校验 | `content_retry_count` | 2 | `status=EXHAUSTED`，降低 confidence，`requires_human_review=true` |

内容校验失败 → `revise_report` → 重新走 `format_validation`（格式计数独立）。

---

## 6. 历史案例与实时证据优先级

| 优先级 | 类型 | evidence_type | 用途 |
|-------|------|---------------|------|
| 1（最高） | 当前日志/指标/Trace | REALTIME | 根因判定主要依据 |
| 2 | 推导结论 | DERIVED | 辅助，须引用 REALTIME evidence_id |
| 3（最低） | 历史案例 | HISTORICAL | 根因假设、排查方向、关键词/指标/Trace 范围、处置参考 |

**禁止**：将 `HISTORICAL` 证据在报告中表述为「当前观测到…」。

精确匹配命中后：
- 写入 `exact_case`，`case_match_type=EXACT`
- 仍执行 `plan_investigation` → 实时 Tool 查询
- 历史案例仅影响 plan 中的 keywords/metrics/trace 推荐

---

## 7. 验收标准

### 7.1 功能验收

- [ ] `POST /api/v1/alerts/investigate` **同步**完成排查并返回 `investigation_id` + report
- [ ] Supervisor 在 Tool 执行**之前**产出 `investigation_plan`
- [ ] 第一轮日志+指标并行后，`review_first_round_results` 再决定是否补查 Trace
- [ ] 精确匹配命中后仍执行实时 Tool 查询
- [ ] 四演示场景 + 12 类策略 + unknown → `generic_fallback`
- [ ] 格式重试 ≤1，超限走确定性模板；内容重试 ≤2，超限 → EXHAUSTED
- [ ] 单 Tool TIMEOUT/FAILED 时 investigation 终态仍为 COMPLETED 或 EXHAUSTED（非 FAILED）
- [ ] LLM 无法调用策略白名单外 Tool
- [ ] GET investigations/timeline/report 可查询历史排查

### 7.2 测试验收

- [ ] `pytest` 全绿，零收费 LLM API
- [ ] 映射表 §2 全部测试用例存在且通过
- [ ] `evaluate_retrieval.py` 输出 demo 数据集 Recall@K、MRR

### 7.3 部署验收

- [ ] Docker Compose：app + mysql + redis + milvus
- [ ] Redis 指纹缓存、MySQL 案例事实、Milvus 向量索引职责正确
- [ ] 持久化仅摘要/引用，不含完整原始日志

### 7.4 文档验收

- [ ] README 说明同步 Demo 模式，不伪装异步任务系统
- [ ] 原业务指标 vs 本地实测指标严格区分

---

## 8. 实施阶段

| 阶段 | 内容 | 状态 |
|-----|------|------|
| 1 | 规划文档 | ✅ Rev.2 |
| 2 | 工程初始化、领域模型、ExecutionPolicy | 待开始 |
| 3 | Tool + Executor + Provider 超时 | 待开始 |
| 4 | 环境/策略/generic_fallback/Mock | 待开始 |
| 5 | RAG 三级检索流程 | 待开始 |
| 6 | Supervisor 两节点 + LangGraph | 待开始 |
| 7 | 双层校验 + 双计数重试 | 待开始 |
| 8 | 同步 API + 持久化 + timeline | 待开始 |
| 9 | Docker Compose | 待开始 |
| 10 | README + 演示 + 全量测试 | 待开始 |

---

## 9. 演示场景（不变）

| 场景 | alert_type | 服务 | 预期根因 |
|-----|-----------|------|---------|
| 1 网关超时 | interface_timeout | gateway-service | 偶发慢 SQL |
| 2 OOM | oom | order-service | 内存泄漏/大对象 |
| 3 RT 突增 | rt_spike | payment-service | 下游依赖慢 |
| 4 错误率升高 | error_rate_high | user-service | 版本兼容问题 |

---

## 10. 告警策略 + Fallback

12 类专用策略 + `configs/strategies/generic_fallback.yaml`：

```yaml
strategy_id: generic_fallback
allowed_tools:
  - query_logs
  - query_metrics
  - query_trace
default_metrics:
  - service_error_rate
  - service_latency
  - service_qps
trace_policy: conditional
confidence_penalty: 0.2
requires_human_confirmation: true
```

未知 `alert_type` → 加载 `generic_fallback`，**不得**策略加载失败。

---

*文档版本：Phase 1 Rev.2 | 2026-07-10*
