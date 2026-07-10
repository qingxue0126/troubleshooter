# ASSUMPTIONS — 智能告警排查系统 Troubleshooter 面试演示版

> 文档版本：Phase 1 Rev.2 | 2026-07-10  
> 记录材料冲突、缺失信息与实现假设。后续实现以本文 + 用户 Prompt 为准，**不得擅自扩大范围**。

---

## 1. 材料来源与缺失

| 预期材料 | 实际状态 | 处理方式 |
|---------|---------|---------|
| `docs/troubleshooter.md` | 不存在 | 使用 `docs/得物_告警排查助手 Troubleshooter_面试版.md` |
| `docs/resume.pdf` | 存在 | 已阅读，映射至 PLAN.md §2 |
| `docs/images/` | 9 张图 | 已阅读 |
| 生产代码 | 不存在 | Mock Provider + 虚构服务名 |

**隐私约束**：简历手机号、邮箱不写入代码/README。

---

## 2. 架构口径冲突（以用户 Prompt + Rev.2 规划为准）

### 2.1 多 Agent vs Tool

| 来源 | 描述 | 面试版决策 |
|-----|------|-----------|
| 技术文章 | Log/Metric/Trace **子 Agent** | **不实现**；README 后续演进 |
| 流程图 | LogAnalysisAgent 命名 | 概念层命名；代码层为 ReadOnlyTool |
| Rev.2 规划 | Supervisor 两节点 + Tool | **当前唯一架构** |

### 2.2 历史案例复用

| 来源 | 描述 | 面试版决策 |
|-----|------|-----------|
| 文章 | 匹配成功直接复用结论 | **不采用** |
| Rev.2 | 精确命中仍执行实时查询；HISTORICAL 不得作 REALTIME | **强制实现** |

### 2.3 工作流顺序（Rev.2 修正）

| 旧规划 | Rev.2 |
|-------|-------|
| 先并行 Tool，后 Supervisor 决策 | 先 `plan_investigation`，再并行，再 `review_first_round_results` |
| 单一 retry_count | `format_retry_count` + `content_retry_count` |
| FORMAT 失败 → 回 LLM 报告 | 确定性 reformat / 模板降级，防无限循环 |

### 2.4 生产功能裁剪

不实现：Kafka、Celery、异步 Worker、飞书推送、前端 UI、SSO、自动修复。

**API 同步 Demo 模式**；README 说明生产可演进为 MQ + Worker，**不得伪装已实现**。

---

## 3. 基础设施职责（明确）

```text
Redis   → 告警指纹查询缓存（fingerprint → case_id）
MySQL   → 历史案例事实存储 + 排查持久化
Milvus  → 历史案例向量索引（embedding）
```

### 3.1 精确匹配流程

```text
fingerprint
→ Redis GET
  ├─ hit  → MySQL GET case by case_id
  └─ miss → MySQL fingerprint index
              ├─ hit  → 回填 Redis → exact_case
              └─ miss → hybrid search (BM25 + Milvus)
```

### 3.2 测试降级

| 组件 | 生产 | 测试 |
|-----|------|------|
| MySQL | Docker | SQLite 内存 |
| Redis | Docker | 内存 dict |
| Milvus | Docker | InMemoryVectorStore |

---

## 4. 技术实现假设

### 4.1 LLM

- 默认 `RuleBasedMockLLMClient`，零 API Key。
- OpenAI 兼容客户端环境变量切换，不进 CI 默认路径。
- Mock LLM 输出 `InvestigationReport` Pydantic 对象，非自由 Markdown。

### 4.2 受约束 ReAct

- **不是**让 LLM 任意构造工具和参数。
- 链路：策略白名单 → Supervisor 选择 → Pydantic 校验 → SecurityPolicy → ToolExecutor。
- LangGraph 外层控制 plan/review/validate 节点；Supervisor 内部 ReAct 限定在白名单内。

**已关闭开放问题 #1**（Rev.1）：并行 Tool 由 `plan_investigation` 产出计划后确定性调度；`review_first_round_results` 决定是否补查。

### 4.3 Embedding

- BGE-M3 为主；失败降级 HashEmbedding。
- 离线评测基于 demo 数据实测，不声称复现 72%→83%。

### 4.4 ExecutionPolicy 与超时

```python
class ExecutionPolicy(BaseModel):
    max_parallel_tools: int = 4
    per_tool_timeout_seconds: float = 5.0
    total_investigation_timeout_seconds: float = 30.0
    max_trace_queries: int = 5
    max_format_retries: int = 1
    max_content_retries: int = 2
```

**两层超时**：
1. ToolExecutor `future.result(timeout)` — 流程级兜底
2. Provider 客户端 connect/read/request timeout — **主防线**

> Future 超时不能可靠终止阻塞线程；Provider 必须自带超时。

单 Tool TIMEOUT/FAILED → 记录 ToolResult，investigation 继续，终态 COMPLETED 或 EXHAUSTED，**非 FAILED**。

### 4.5 重试语义（Rev.2）

| 类型 | 计数器 | 上限 | 超限行为 |
|-----|--------|------|---------|
| 格式 | format_retry_count | 1 | deterministic_reformat → 仍失败 → 模板强制（format_degraded） |
| 内容 | content_retry_count | 2 | status=EXHAUSTED，降 confidence，requires_human_review |

**已删除**单一 `retry_count`。

内容失败 `revise_report` 后重新进入 `format_validation`（格式计数独立，不重置）。

### 4.6 报告格式

```text
LLM → InvestigationReport (Pydantic v2)
    → FormatValidator
    → MarkdownRenderer（确定性）
    → rendered_report
    → Content Validation（ValidationContext）
```

ValidationAgent 输入为 `ValidationContext`，非仅 Markdown 字符串。

### 4.7 校验职责

- **规则程序**（EvidenceValidator）：事实一致性 — evidence_id、指标溯源、HISTORICAL 误用、越权声明
- **LLM Validator**：语义一致性 — 根因合理性、过度断言、置信度匹配

### 4.8 Evidence 模型

- `source`: LOG / METRIC / TRACE / HISTORY
- `evidence_type`: REALTIME / HISTORICAL / DERIVED
- 日志/指标/Trace 默认 REALTIME；历史案例 HISTORICAL

### 4.9 告警策略

- 12 类专用 YAML + `generic_fallback.yaml`
- 未知 alert_type **不得**加载失败；走 fallback，confidence_penalty=0.2

### 4.10 持久化

- MySQL：告警、排查、ToolResult 摘要、Evidence 元数据、Timeline、历史案例
- **不**将完整原始日志写入 MySQL
- Mock 原始数据存 demo_data/ 本地 JSON

### 4.11 环境映射

- `configs/environments.yaml`，5 套虚构环境
- LLM 不参与环境转换

### 4.12 演示服务命名

| 文章 | 演示版 |
|-----|--------|
| 效率网关 | gateway-service |
| 舆情管理端 | opinion-service |

---

## 5. 指标声明边界

### A. 原业务背景（README 引用，非本地实测）

- 11 服务、10+ 告警
- 中位排查 ~20min → 4.4min
- 工具查询 ~30s → 15s
- Recall@5：72% → 83%

### B. 本地演示版（pytest / evaluate_retrieval 实测）

- 并行 vs 串行耗时
- demo 数据集 Recall@K、MRR
- 四场景 E2E
- **不得**将 A 当作 B

---

## 6. 已关闭的开放问题

| # | Rev.1 问题 | Rev.2 决策 |
|---|-----------|-----------|
| 1 | Supervisor ReAct vs 确定性并行 | plan → execute → review 三阶段；Supervisor 两节点 + 策略白名单 |
| 2 | Redis vs MySQL 精确匹配 | Redis 缓存 + MySQL 权威；命中回填 |
| 3 | Alembic 引入时机 | 阶段 2 与 SQLAlchemy 同步 |

---

## 7. 依赖版本假设

- Python ≥ 3.11
- Pydantic v2、LangChain ≥ 0.3、LangGraph ≥ 0.2
- rank-bm25、pymilvus
- BGE-M3：sentence-transformers 或 FlagEmbedding（阶段 5 选定）

---

*文档版本：Phase 1 Rev.2 | 2026-07-10*
