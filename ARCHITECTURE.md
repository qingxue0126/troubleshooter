# ARCHITECTURE — 智能告警排查系统 Troubleshooter 面试演示版

> 文档版本：Phase 1 Rev.2 | 2026-07-10

## 1. 设计目标

```
Supervisor 排查 Agent（plan + review 两节点）
  + 独立 ConclusionValidationAgent（规则校验 + LLM 语义校验）
  + 5 个只读 Tool
  + LangGraph 状态机编排
  + 同步 API Demo 模式
```

**不是**生产系统复刻；**不**将日志/指标/Trace 实现为独立推理子 Agent；**不**引入 Celery/Kafka/异步 Worker。

---

## 2. 逻辑分层

```
┌─────────────────────────────────────────────────────────────┐
│  API Layer (FastAPI) — 同步 Demo 模式                        │
│  POST investigate · GET investigation/timeline/report       │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│  Workflow Layer (LangGraph + InvestigationStatus 状态机)       │
└───────────────────────────┬─────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
┌───────────────┐  ┌───────────────┐  ┌───────────────────┐
│ Supervisor    │  │ Validation    │  │ Rules             │
│ plan · review │  │ Agent (LLM)   │  │ Format · Evidence │
└───────┬───────┘  └───────────────┘  └───────────────────┘
        │
┌───────▼───────────────────────────────────────────────────┐
│  Tool Layer — 受约束 ReAct                                   │
│  Strategy 白名单 → Pydantic 参数 → SecurityPolicy → Executor │
└───────┬───────────────────────────────────────────────────┘
        │
┌───────▼──────────┐  ┌──────────────┐  ┌──────────────────┐
│ Provider (Mock)  │  │ RAG Layer    │  │ Data Layer       │
│ + 客户端超时      │  │ BM25·Milvus  │  │ MySQL·Redis·Milvus│
└──────────────────┘  └──────────────┘  └──────────────────┘
```

---

## 3. LangGraph 工作流

### 3.1 状态图（Mermaid）

```mermaid
flowchart TD
    START --> VALIDATE[validate_alert]
    VALIDATE --> NORM[normalize_environment]
    NORM --> FP[generate_fingerprint]
    FP --> EXACT[exact_case_match]

    EXACT -->|未命中| HYBRID[hybrid_case_search]
    EXACT -->|命中| STRATEGY[load_strategy]
    HYBRID --> STRATEGY

    STRATEGY --> PLAN[plan_investigation]
    PLAN --> EXECUTE[execute_parallel_tools]
    EXECUTE --> REVIEW[review_first_round_results]

    REVIEW --> MORE{需要补充查询?}
    MORE -->|Trace| TRACE[query_trace]
    MORE -->|EndpointErrors| ENDPOINT[query_endpoint_errors]
    MORE -->|其他白名单Tool| EXTRA[execute_extra_tools]
    MORE -->|不需要| AGG[aggregate_evidence]

    TRACE --> AGG
    ENDPOINT --> AGG
    EXTRA --> AGG

    AGG --> REPORT[generate_structured_report]
    REPORT --> FORMAT[format_validation]

    FORMAT -->|失败且可修复| REFORMAT[deterministic_reformat]
    REFORMAT --> FORMAT
    FORMAT -->|通过| CONTENT[content_validation]
    FORMAT -->|超过格式上限| DEGRADED[mark_format_degraded]
    DEGRADED --> CONTENT

    CONTENT -->|通过| COMPLETE[mark_completed]
    CONTENT -->|失败且content_retry<2| REVISE[revise_report]
    REVISE --> FORMAT
    CONTENT -->|失败且达到上限| EXHAUST[mark_exhausted]

    COMPLETE --> PERSIST[persist_result]
    EXHAUST --> PERSIST
    PERSIST --> END([返回 investigation_id + report + timeline])
```

### 3.2 节点职责

| 节点 | InvestigationStatus | 类型 | 说明 |
|-----|---------------------|------|------|
| `validate_alert` | VALIDATING | 确定性 | Pydantic 校验 AlertEvent；失败 → FAILED |
| `normalize_environment` | NORMALIZING | 确定性 | environments.yaml 映射 |
| `generate_fingerprint` | SEARCHING_CASES | 确定性 | 5 维 MD5 指纹 |
| `exact_case_match` | SEARCHING_CASES | IO | Redis → MySQL 精确匹配 |
| `hybrid_case_search` | SEARCHING_CASES | IO | BM25 + Milvus RRF Top5 |
| `load_strategy` | PLANNING | 确定性 | YAML 策略；未知类型 → generic_fallback |
| `plan_investigation` | PLANNING | LLM | Supervisor 生成第一轮 Tool 计划 |
| `execute_parallel_tools` | QUERYING_TOOLS | 并发 | ToolExecutor 执行 round_one |
| `review_first_round_results` | REVIEWING_RESULTS | LLM | Supervisor 决定是否补查 |
| `query_trace` / `query_endpoint_errors` / `execute_extra_tools` | QUERYING_TOOLS | IO | 补充轮 Tool，受白名单约束 |
| `aggregate_evidence` | AGGREGATING | 确定性 | ToolResult → Evidence（标注 REALTIME/HISTORICAL） |
| `generate_structured_report` | GENERATING_REPORT | LLM | 输出 InvestigationReport |
| `format_validation` | VALIDATING_REPORT | 规则 | Pydantic v2 字段校验 |
| `deterministic_reformat` | RETRYING | 确定性 | 模板修复；format_retry_count += 1 |
| `mark_format_degraded` | VALIDATING_REPORT | 确定性 | 超限强制模板，继续内容校验 |
| `content_validation` | VALIDATING_REPORT | 规则+LLM | EvidenceValidator + ValidationAgent |
| `revise_report` | RETRYING | LLM | 携带 ValidationIssue 修订；content_retry_count += 1 |
| `mark_completed` | COMPLETED | 确定性 | 终态 |
| `mark_exhausted` | EXHAUSTED | 确定性 | 终态，降 confidence，requires_human_review |
| `persist_result` | — | IO | 写 MySQL + Redis 缓存 |

### 3.3 受约束 ReAct 执行链路

```text
alert_type
→ 加载 YAML 策略（或 generic_fallback）
→ 获取 allowed_tools 白名单
→ Supervisor 从白名单中选择 Tool + 参数
→ Pydantic 校验 ToolCall 参数
→ SecurityPolicy 二次校验（endpoint、trace 数量等）
→ ToolExecutor 执行（并发 / 超时 / 异常捕获）
→ ToolResult 回写 State
→ Supervisor review / 生成报告
```

**禁止**：
- LLM 动态创建不存在的工具名
- LLM 绕过策略白名单
- LLM 直接执行命令
- LLM 生成未经校验的查询参数

**职责划分**：

| 组件 | 职责 |
|-----|------|
| YAML 策略 | 限定 Tool 白名单、默认指标/关键词、trace 策略、安全边界 |
| SupervisorAgent | 白名单内观察、决策、补充查询、报告生成 |
| ToolExecutor | 并发、超时、异常、结构化 ToolResult |
| SecurityPolicy | 拒绝 `/` endpoint、空 endpoint、超 trace 上限等 |

---

## 4. InvestigationStatus 状态转换表

| 当前状态 | 触发条件 | 下一状态 | 异常处理 |
|---------|---------|---------|---------|
| RECEIVED | 收到 investigate 请求 | VALIDATING | — |
| VALIDATING | AlertEvent 校验通过 | NORMALIZING | 校验失败 → **FAILED** |
| VALIDATING | 校验失败 | FAILED | 返回 400，不启动排查 |
| NORMALIZING | 环境映射成功 | SEARCHING_CASES | 歧义 → 日志告警，取首个匹配 |
| NORMALIZING | 映射失败 | SEARCHING_CASES | environment=UNKNOWN，降 confidence |
| SEARCHING_CASES | 指纹生成完成 | SEARCHING_CASES | — |
| SEARCHING_CASES | Redis/MySQL 精确命中 | PLANNING | 设置 exact_case, case_match_type=EXACT |
| SEARCHING_CASES | 精确未命中 | SEARCHING_CASES | hybrid_case_search |
| SEARCHING_CASES | 混合检索完成 | PLANNING | retrieved_cases, case_match_type=HYBRID/NONE |
| PLANNING | 策略加载成功 | PLANNING | 未知类型 → generic_fallback |
| PLANNING | plan_investigation 完成 | QUERYING_TOOLS | — |
| QUERYING_TOOLS | 第一轮 Tool 执行完成 | REVIEWING_RESULTS | 单 Tool TIMEOUT/FAILED → 记录，**继续** |
| REVIEWING_RESULTS | review 决定不补查 | AGGREGATING | — |
| REVIEWING_RESULTS | review 决定补查 | QUERYING_TOOLS | 执行 Trace/Endpoint/Extra |
| QUERYING_TOOLS | 补充 Tool 完成 | AGGREGATING | 同上，不 → FAILED |
| AGGREGATING | 证据聚合完成 | GENERATING_REPORT | — |
| GENERATING_REPORT | 报告对象生成 | VALIDATING_REPORT | — |
| VALIDATING_REPORT | 格式校验通过 | VALIDATING_REPORT | 进入 content_validation |
| VALIDATING_REPORT | 格式失败且 format_retry < 1 | RETRYING | deterministic_reformat |
| VALIDATING_REPORT | 格式失败且 format_retry ≥ 1 | VALIDATING_REPORT | mark_format_degraded → content |
| VALIDATING_REPORT | 规则+LLM 内容通过 | **COMPLETED** | requires_human_review 按策略 |
| VALIDATING_REPORT | 内容失败且 content_retry < 2 | RETRYING | revise_report → FORMAT |
| VALIDATING_REPORT | 内容失败且 content_retry ≥ 2 | **EXHAUSTED** | 降 confidence，requires_human_review=true |
| COMPLETED / EXHAUSTED | persist 成功 | 终态 | — |
| * | 配置错误 / DB 不可用 / 不可恢复异常 | **FAILED** | 与 Tool 失败区分 |

**终态语义**：

| 终态 | 含义 |
|-----|------|
| COMPLETED | 格式+内容校验通过，返回报告 |
| EXHAUSTED | 内容重试达上限，返回当前最优结果 + 人工复核标记 |
| FAILED | 输入无效、配置错误、系统级不可恢复错误 |

> **单个 Tool 超时或失败不会令 investigation 进入 FAILED。**

---

## 5. ExecutionPolicy 与两层超时

```python
class ExecutionPolicy(BaseModel):
    max_parallel_tools: int = 4
    per_tool_timeout_seconds: float = 5.0
    total_investigation_timeout_seconds: float = 30.0
    max_trace_queries: int = 5
    max_format_retries: int = 1
    max_content_retries: int = 2
```

### 5.1 两层超时机制

| 层级 | 负责方 | 作用 |
|-----|--------|------|
| **L1 — ToolExecutor** | `ThreadPoolExecutor` + `future.result(timeout=...)` | 流程级隔离；超时返回 TIMEOUT ToolResult，不阻塞整图 |
| **L2 — Provider 客户端** | HTTP / DB / RPC 客户端配置 | 连接超时、读取超时、请求超时 |

> **重要**：`Future.result(timeout=...)` **不能可靠终止**已开始执行的阻塞线程。因此**不能只依赖** Future 超时；Provider 客户端自身必须设置连接、读取和请求超时。ToolExecutor 超时是兜底，Provider 超时是主防线。

### 5.2 排查总超时

`total_investigation_timeout_seconds` 作为 LangGraph 图级 watchdog（可选节点包装），超时后尽力返回已有证据 + EXHAUSTED/降级报告，而非 FAILED。

---

## 6. 基础设施职责

### 6.1 三组件分工

| 组件 | 职责 | 存储内容 |
|-----|------|---------|
| **Redis** | 告警指纹查询缓存 | `fingerprint → case_id`；可选 investigation 进度缓存 |
| **MySQL** | 历史案例事实存储 + 排查持久化 | 案例全量字段、告警事件、排查任务、ToolResult 摘要、Evidence 元数据、Timeline |
| **Milvus** | 历史案例向量索引 | case_id + embedding vector（BGE-M3） |

### 6.2 精确匹配流程

```text
生成 fingerprint
→ 查询 Redis
→ Redis 命中：根据 case_id 从 MySQL 读取案例
→ Redis 未命中：查询 MySQL fingerprint 索引
→ MySQL 命中：回填 Redis 缓存
→ Redis 和 MySQL 均未命中：进入 BM25 + Milvus 混合检索
```

**精确匹配命中后仍必须执行当前告警的实时 Tool 查询。**

历史案例仅用于：
- 提供根因**假设**
- 推荐排查方向
- 推荐日志关键词 / 指标 / Trace 查询范围
- 提供处置参考

**不得**直接将历史案例根因作为当前告警根因。

### 6.3 混合检索（精确未命中时）

```text
BM25(keyword_retriever) ──┐
                          ├─ RRF 融合 → 去重 → Top 5 → MySQL 补全案例详情
Milvus(vector_retriever) ─┘
```

---

## 7. 历史案例与实时证据优先级

```
优先级（高 → 低）：
  REALTIME (LOG / METRIC / TRACE)
    > DERIVED（须引用 REALTIME evidence_id）
    > HISTORICAL（source=HISTORY, evidence_type=HISTORICAL）
```

Validation 检查：
- 报告 `key_evidence` 中的 evidence_id 必须存在于 `evidences`
- `evidence_type=HISTORICAL` 不得在 root_cause 中表述为「当前观测」
- 根因判定须至少有一条 REALTIME 证据支撑（或 EXHAUSTED 降级声明证据不足）

---

## 8. ValidationAgent 输入与职责边界

```python
class ValidationContext(BaseModel):
    alert: AlertEvent
    report: InvestigationReport
    tool_results: list[ToolResult]
    evidences: list[Evidence]
    historical_cases: list[HistoricalCase]
```

ValidationAgent **不**只读取 Markdown；必须接收 `ValidationContext` 完整上下文。

### 8.1 规则程序校验（EvidenceValidator / FormatValidator）

**负责事实一致性**（零/低 LLM 依赖）：

| 检查项 | 失败 layer |
|-------|-----------|
| InvestigationReport Pydantic 字段完整性 | FORMAT |
| evidence_id 是否存在 | RULE |
| 指标名称是否存在于 ToolResult.data | RULE |
| 指标值能否追溯到 ToolResult | RULE |
| 引用指标的 ToolResult.status == SUCCESS | RULE |
| 指标时间范围与告警 occurred_at 一致 | RULE |
| 历史案例是否被写成当前实时证据 | RULE |
| 是否声称执行重启/回滚/扩容/改配置 | RULE |
| requires_human_confirmation == true | RULE |

### 8.2 LLM ValidationAgent

**负责语义一致性**：

| 检查项 |
|-------|
| 根因与证据是否语义一致 |
| 是否存在过度断言 |
| 修复建议是否合理可执行 |
| 置信度是否与证据充分程度匹配 |

### 8.3 格式校验与无限循环防护

```text
1. LLM 输出 InvestigationReport 结构化对象
2. Pydantic v2 校验字段
3. 确定性 MarkdownRenderer 渲染 rendered_report
4. format_retry_count / content_retry_count 分别计数
5. 格式超限 → deterministic_reformat（1 次）→ 仍失败 → 模板强制填充（mark_format_degraded）
6. 内容超限 → EXHAUSTED
```

**不存在** FORMAT 失败 → 回 LLM 无限循环的路径。

---

## 9. 持久化职责

| 数据 | 存储位置 | 说明 |
|-----|---------|------|
| 告警事件 | MySQL | alert 原始字段 + investigation_id |
| 排查任务 | MySQL | status, timestamps, strategy_id |
| ToolResult 摘要 | MySQL JSON | status, message, duration, 脱敏 data 摘要 |
| Evidence 元数据 | MySQL | evidence_id, source, evidence_type, summary, raw_reference |
| Timeline | MySQL | 事件类型 + 摘要 + metadata |
| 历史案例 | MySQL | 事实存储，fingerprint 索引 |
| 指纹缓存 | Redis | fingerprint → case_id |
| 可选排查进度 | Redis | investigation_id → 当前 status（Demo 轮询可选） |
| Embedding | Milvus | case_id + vector |
| Mock 原始日志/指标/Trace | 本地 JSON | demo_data/，运行时读取，**不**写入 MySQL |

**MySQL 不存完整原始日志**，仅持久化：
- 脱敏摘要
- 查询条件
- 原始数据引用（demo_data 路径 / provider query id）
- 证据哈希
- 必要结构化字段

---

## 10. API 设计 — 同步 Demo 模式

### 10.1 执行模式

**当前面试演示版采用同步模式**：

```text
POST /api/v1/alerts/investigate
  → 当前 HTTP 请求内完成完整 LangGraph 流程
  → 返回 investigation_id + report + timeline 摘要
```

**暂不引入**：Celery、Kafka、独立后台 Worker、分布式任务调度。

**生产演进方向**（README 说明，不实现）：

```text
告警 → MQ → Worker 异步排查 → 轮询/推送结果
```

当前版本**不得**伪装成已实现异步任务系统。

### 10.2 接口清单

| Method | Path | 说明 |
|--------|------|------|
| POST | `/api/v1/alerts/investigate` | 同步排查，返回 investigation_id |
| GET | `/api/v1/investigations/{investigation_id}` | 排查状态与摘要 |
| GET | `/api/v1/investigations/{investigation_id}/timeline` | 完整时间线 |
| GET | `/api/v1/investigations/{investigation_id}/report` | 结构化报告 + rendered_report |
| GET | `/api/v1/cases/search?q=` | 混合检索调试 |
| GET | `/health` | 存活 |
| GET | `/ready` | MySQL/Redis/Milvus 就绪 |

---

## 11. 报告生成链路

```text
Supervisor / Mock LLM
  → InvestigationReport (Pydantic v2 model_validate)
  → FormatValidator（字段完整性）
  → MarkdownRenderer（确定性模板，无 LLM）
  → rendered_report: str
  → Content Validation（ValidationContext）
```

---

## 12. 安全架构

| 层级 | 措施 |
|-----|------|
| 策略 | allowed_tools 白名单 |
| 参数 | Pydantic + SecurityPolicy |
| Tool | ReadOnlyTool 抽象 |
| Provider | 仅 query 方法 + 客户端超时 |
| Output | requires_human_confirmation 强制 |
| 日志 | 脱敏 token/手机/邮箱/Cookie |
| Validation | 检测越权操作幻觉 |

---

## 13. 可观测性 — Timeline 事件

`ALERT_RECEIVED` · `ENV_NORMALIZED` · `FINGERPRINT_GENERATED` · `CASE_EXACT_HIT` · `CASE_HYBRID_SEARCH` · `STRATEGY_LOADED` · `PLAN_CREATED` · `TOOL_STARTED` · `TOOL_COMPLETED` · `TOOL_TIMEOUT` · `TOOL_FAILED` · `REVIEW_COMPLETED` · `REPORT_GENERATED` · `FORMAT_VALIDATION` · `FORMAT_DEGRADED` · `CONTENT_VALIDATION` · `RETRY` · `COMPLETED` · `EXHAUSTED` · `FAILED`

不记录 LLM 隐藏思维链；仅记录工具选择、参数摘要、返回摘要、证据引用、简短决策说明。

---

## 14. 部署架构

```yaml
services:
  app:      # FastAPI + LangGraph
  mysql:    # 事实存储 + 排查持久化
  redis:    # 指纹缓存
  milvus:   # 向量索引
```

pytest 默认：SQLite 内存 + 内存 Redis + InMemoryVectorStore。

---

## 15. 后续演进（仅文档）

- 异步 MQ + Worker
- Log/Metric/Trace 升级为独立推理子 Agent
- 飞书推送 / 前端 UI

---

*文档版本：Phase 1 Rev.2 | 2026-07-10*
