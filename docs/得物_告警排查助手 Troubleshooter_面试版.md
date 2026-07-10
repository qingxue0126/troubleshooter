# 得物\|告警排查助手 Troubleshooter\_面试版

# 用 LLM Agent 重构告警排查流程｜得物技术

原创 溪石 得物技术 *2026年6月3日 18:30* *上海* 17人

# 一、引言

告警来了，第一反应是打开日志平台搜关键词，切到 APM 看监控曲线，再去链路追踪系统找 trace 详情。三个平台来回切换，最后发现只是上游 GC 抖动导致的瞬间超时，一分钟后就自愈了。**这类告警排查通常需要 10～30 分钟，主要耗时不在分析本身，而在于频繁登录不同平台、拼凑分散的数据。**

此外，**排查效率高度依赖个人经验**，新人面对告警往往不知道该先看什么。

于是我们做了 **Troubleshooter**——用 LLM Agent 自动完成告警的数据采集、根因分析和处置建议生成。上线后，**中位数排查耗时**从 20 分钟左右降到 4\.4 分钟，覆盖了 11 个服务和 10\+ 种告警类型。

![caxjDOna\.png](图片和附件/caxjDOna.png)

# 二、架构设计

## 分层架构图

整体采用分层设计，核心原则是告警接入与排查执行解耦——接入层只负责接收和持久化，排查由独立的调度器异步触发。

![gzVYYUiL\.png](图片和附件/gzVYYUiL.png)

## **技术栈**

## Agent 框架技术选型

在本系统中，Agent 编排层采用 **LangGraph \+ LangChain 组合方案**，以同时满足单 Agent 推理能力与多 Agent 流程编排的需求。

### 选型背景

告警排查场景具有以下特点：

- 需要基于告警内容进行**意图识别与动态路由**

- 涉及日志、指标、Trace 等多个数据源的**多 Agent 协同排查**

- 排查过程依赖 LLM 的 **ReAct 推理（思考\-行动\-观察循环）**

- 不同排查任务之间存在**并行执行需求（降低整体耗时）**

- 整体流程需具备**可控性、可观测性与可扩展性**

### 框架选型方案

**（1）LangChain：用于单 Agent 推理能力构建**

基于 LangChain 构建各子 Agent（如 Log Agent、Metric Agent），主要承担：

- 提供标准化 **ReAct Agent 实现（Thought / Action / Observation）**

- 封装 Tool 调用机制（日志查询、指标查询、Trace 分析等） 

- 支持模型调用拦截、工具异常处理等能力 

- 降低推理链路开发成本，实现开箱即用 

**（2）LangGraph：用于多 Agent 编排与执行控制**

基于 LangGraph 构建整体排查流程，主要承担：

- 构建 **基于 DAG 的 Agent 工作流**

- 实现 Router Agent → 多 Agent → Summary Agent 的流程编排 

- 支持多 Agent **并行执行（如日志与指标查询并发）**

- 提供显式状态管理（State），实现跨 Agent 数据共享 

- 提升流程可控性（避免传统 Agent 黑盒问题） 

### 组合架构设计

整体采用“**LangGraph 负责编排，LangChain 负责推理**”的分层设计：

- 在 LangGraph 中定义工作流节点（Router / 并行 Agent / Summary） 

- 每个执行节点内部使用 LangChain Agent 实现 ReAct 推理 

- 通过 State 在各节点间传递告警上下文与中间结果 

### 关键能力设计

**（1）ReAct 推理能力**

- 基于 LangChain 内置 Agent 实现完整推理循环 

- 支持多 Tool 动态选择与调用 

- 支持推理过程日志记录，提升可观测性 

**（2）多 Agent 并行执行**

- 基于 LangGraph \+ asyncio 实现并发执行 

- 日志查询、指标查询等 I/O 密集任务并行处理 

- 显著降低整体排查时延 

**（3）状态驱动的流程控制**

- 构建统一 State（告警信息、排查结果等） 

- 各 Agent 通过 State 进行数据共享 

- 避免多 Agent 间耦合 

**（4）工程可控性**

- 相较于单一 Agent 框架，引入显式流程编排 

- 支持流程调试、节点级监控与异常定位 

- 满足生产环境稳定性要求 

### 选型结论

相比单独使用 LangChain 或 LangGraph：

- LangChain 虽具备完善的 Agent 能力，但缺乏复杂流程编排能力 

- LangGraph 虽适合流程控制，但需自行实现推理逻辑 

因此，本系统采用两者结合的方式：

> **利用 LangChain 构建单 Agent 推理能力，利用 LangGraph 实现多 Agent 编排与并行执行，在保证开发效率的同时提升系统可控性与扩展性。**
> 
> 

### 扩展性设计（可选加分项）

- Tool 层标准化（日志 / 指标 / Trace 接口解耦） 

- 支持新增 Agent（如 DB Agent、Config Agent）无侵入接入 

- 支持替换底层模型（Qwen / GPT / Claude）

# 三、核心流程

**完整排查链路：**

![ac3F9bUS\.png](图片和附件/ac3F9bUS.png)

**核心步骤说明：**

- **告警接入**：接收告警数据，生成唯一事件 ID；

- **指纹生成**：提取 5 维度特征（服务名、告警类型、错误模式、指标名、错误摘要），生成 32 位 MD5 指纹；

    > 告警指纹就是给每一类相似告警生成一个固定编号，相同问题尽量得到相同编号。
    > 
    > 

- **知识匹配**：在知识库中检索相似记录，匹配成功则直接复用历史结论；

    ```Python
    新告警
      ↓
    生成 MD5 指纹
      ↓
    MySQL / Redis 精确匹配
      ├─ 命中：直接关联历史案例
      └─ 未命中：
           ↓
       生成告警语义向量
           ↓
       Milvus 检索相似故障案例
           ↓
       召回历史工单、复盘、SOP
           ↓
       与日志、指标、Trace 实时证据一起交给 Agent
    ```

    Milvus 中可以存储或关联这些内容：

    - 服务名、告警类型、错误模式； 

    - 错误摘要和现象描述； 

    - 指标异常特征； 

    - 历史根因； 

    - 处理方案； 

    - 工单或复盘文档编号； 

    - 告警文本对应的向量。

- **AI 排查**：**Supervisor Agent** 编排排查，执行 ReAct 推理循环；

- **结论验收**：独立 **Validation Agent** 检查根因明确性和处置建议完整性；

- **报告推送**：生成 Markdown 格式报告，推送到飞书群组；

- **知识沉淀**：运维确认后的结论存入知识库。

# 四、AI 排查引擎：ReAct Agent 实战

这是整个系统最核心的部分。我们使用了基于 **LangGraph 的 ReAct Agent**（结合 LangChain 工具体系实现），它完整实现了经典的 ReAct 推理循环：

```Plain Text
LLM 思考 → 选择工具 → 执行工具 → 观察结果 → 继续思考 → ... → 输出结论
```

## **SupervisorAgent：不是简单地调 Prompt**

很多人以为「AI 排查」就是构造一个 Prompt 丢给大模型。但实际中，LLM 无法凭空知道你的服务当前 QPS 是多少、错误日志里写了什么、调用链哪个环节超时了，它必须通过 **工具调用（Tools）** 获取真实数据。

SupervisorAgent 的核心设计如下：

```Python
from typing import Dict, Any
from langchain.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent


class SupervisorAgent:

    def __init__(self, model: ChatOpenAI, validation_agent):
        self.model = model
        self.validation_agent = validation_agent
        self.max_retries = 2

    # === Tools 定义（暴露给 ReAct Agent） ===

    @tool("query_logs", description="查询并分析应用日志，返回排查摘要")
    def query_logs(self, service_name: str, minutes: int) -> str:
        # TODO: 调用日志系统
        return f"[logs] service={service_name}, last={minutes}min"

    @tool("query_metrics", description="查询服务监控指标（QPS/RT/错误率/CPU/内存/GC）")
    def query_metrics(self, service_name: str, metric_types: str) -> str:
        # TODO: 调用监控系统
        return f"[metrics] service={service_name}, metrics={metric_types}"

    @tool("query_trace", description="通过 traceId 查询分布式调用链详情")
    def query_trace(self, trace_id: str) -> str:
        # TODO: 调用 trace 系统
        return f"[trace] trace_id={trace_id}"

    @tool("query_endpoint_errors", description="无 traceId 时，通过接口路径查询错误日志并提取 traceId")
    def query_endpoint_errors(self, service_name: str, endpoint: str) -> str:
        # TODO: 查询错误日志并提取 traceId
        return f"[endpoint_errors] service={service_name}, endpoint={endpoint}"

    # === 核心排查流程 ===

    def investigate(self, event: Dict[str, Any]) -> Dict[str, Any]:
        # 1. 动态构建 system prompt（策略 or 兜底）
        dynamic_instruction = self.build_dynamic_instruction(event)

        # 2. 构建 ReAct Agent
        agent = create_react_agent(
            model=self.model,
            tools=[
                self.query_logs,
                self.query_metrics,
                self.query_trace,
                self.query_endpoint_errors
            ],
        )

        current_prompt = dynamic_instruction

        # 3. 验收循环（带反馈修正）
        for attempt in range(self.max_retries + 1):
            response = agent.invoke({
                "messages": [("user", current_prompt)]
            })

            response_text = response["messages"][-1].content

            # 结论验收
            validation = self.validation_agent.validate(
                response_text=response_text,
                event_id=event.get("id")
            )

            if validation["passed"]:
                break

            # 不通过：注入反馈，让 LLM 修正
            feedback = validation["feedback"]
            current_prompt = self.build_retry_prompt(
                feedback,
                response_text
            )

        return {
            "result": response_text,
            "status": "completed"
        }

    # === 辅助方法 ===

    def build_dynamic_instruction(self, event: Dict[str, Any]) -> str:
        return f"""
你是一个 AIOps 排查专家，请分析以下告警事件：
{event}

你可以使用工具查询日志、指标和调用链。
请基于证据推理，逐步分析，并最终给出结论和建议。
"""

    def build_retry_prompt(self, feedback: str, previous_answer: str) -> str:
        return f"""
上一次分析存在问题：

{feedback}

请基于以下回答进行修正：

{previous_answer}

要求：
1. 必须基于工具数据
2. 给出明确根因
3. 提供可执行建议
"""
```

> 如果下一步要做生产化，可以继续细化：
> 
> - 改成 **async \+ 并发工具调用版本**
> 
> - 或升级为 **LangGraph 多节点 DAG（真正 Supervisor 架构）**
> 
> - 或加上 **记忆 / 多轮排查上下文**
> 
> 



## **四个排查工具的设计哲学**

在 Python 实现中，四类排查能力被抽象为 **Agent Tools（函数级工具）**，由 ReAct Agent 在推理过程中自主选择调用。每个工具不仅是数据查询接口，还承担**数据预处理与结构化分析职责**，以降低 LLM 推理负担。

### **工具一：query\_logs——日志查询与分析**

日志是排查的第一入口。

该工具通过 **WebSocket** 连接日志平台，按照优先级分批检索日志数据：

```Plain Text
查询优先级: 
  trace_id > exception_name > endpoint > keywords
```

**核心设计：**

- **分批查询机制**：按优先级逐层缩小范围，提高命中率

- **异步分析：**每一批日志返回后，立即触发 LLM 子任务进行摘要分析

- **结果聚合**：最终将各批次分析结果进行汇总，输出统一结论

- **日志去重：**通过 LogDeduplicator 对日志进行聚合，防止同一请求的重复日志占据分析窗口，干扰分析。

**目标：**让 LLM 看到的是“信息密度高的日志摘要”，而不是原始日志流



### **工具二：query\_metrics——监控指标查询**

该工具用于获取多维度监控指标数据，支持以下 10 个维度的指标查询：

```Plain Text
qps, rt, error_rate, container_cpu, container_memory,
percentile_rt, gc_count, gc_rt, qps_top10, rt_top10
```

**核心设计：**

- **LLM 可以根据告警类型自主决定查询哪些维度。**比如：

    - OOM 告警时，LLM 通常会自主选择 qps,rt,containerCpu,containerMemory,gcCount,gcRt 全维度查询；

    - 接口 RT 突增时，则关注 qps,rt,percentileRt,rttop10。

- **环境隔离设计：**

    因为 APM 查询参数中环境代码不同，通过 MetricService 接口为不同环境（csprd/oa/pre/t1）提供了可插拔的实现——生产环境用 csprd\-proxy，测试环境用 t1\-proxy。

- **统一输出结构**
所有指标结果会被格式化为结构化文本，便于 LLM 理解

**目标：**让 LLM“按需取数”，而不是一次性喂所有指标。



### **工具三：query\_trace——分布式链路追踪**

当告警带有`trace_id`时，该工具直接查询 APM 获取 Span 树，渲染为格式化文本后交给 LLM 分析。它能识别出哪个下游依赖变慢、哪个环节抛出了异常。



### **工具四：query\_endpoint\_errors ——接口错误排查**

当没有`trace_id`但有明确的接口路径时，这个工具会查询该接口的错误日志，通过正则提取所有`trace_id`，再逐个分析。有个重要的防护逻辑：当 endpoint 为根路径 "/" 时，拒绝执行——匹配所有请求的查询不具备排查意义。

**核心设计：**

1. 查询该接口的错误日志

2. 使用正则提取所有 `trace_id`

3. 对每个 trace\_id 调用 `query_trace` 进行分析



## **动态策略组装**

不同服务、不同告警类型的排查思路差异很大，比如 OOM 告警要关注 GC 指标和堆内存，接口超时要关注 QPS 突变和下游依赖延迟。

因此，我们设计了**可动态加载的排查策略匹配机制**，核心思路是：

- 按`(service_name, alert_type)`从数据库精确匹配排查策略

- 未匹配时使用内置兜底策略（fallback）

- 运维人员可以通过前端页在线编辑策略内容，无需改代码

- 最终拼装为 LLM 的 `instruction`

```Java
instruction = ROLE + strategy(service_name, alert_type) + OUTPUT_FORMAT
```

## **工具超时隔离**

外部系统（日志平台、APM、监控系统）不一定稳定，因此每个工具调用必须具备**超时控制与降级能力**。核心机制：

- 独立线程池执行工具

- 使用 `Future.result(timeout=...)` 控制超时 

- 超时立即取消任务

- 返回结构化降级结果，保证 Agent 可继续推理

### 核心实现

```Python
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class ToolResult:
    status: str
    message: str
    data: Any = None

    @staticmethod
    def success(data: Any):
        return ToolResult(status="SUCCESS", message="OK", data=data)

    @staticmethod
    def timed_out(msg: str):
        return ToolResult(status="TIMEOUT", message=msg)

    @staticmethod
    def failed(msg: str):
        return ToolResult(status="FAILED", message=msg)


class Tool:
    """
    工具接口定义（统一规范）
    """

    def execute(self, parameters: Dict[str, Any]) -> ToolResult:
        raise NotImplementedError

    def timeout_seconds(self) -> int:
        return 5  # 默认超时时间（可被具体工具覆盖）


class ToolExecutor:
    """
    工具执行器：负责超时隔离
    """

    def __init__(self, max_workers: int = 10):
        self.executor = ThreadPoolExecutor(max_workers=max_workers)

    def execute_with_timeout(self, tool: Tool, parameters: Dict[str, Any]) -> ToolResult:
        future = self.executor.submit(tool.execute, parameters)

        try:
            return future.result(timeout=tool.timeout_seconds())

        except TimeoutError:
            future.cancel()
            return ToolResult.timed_out("工具执行超时")

        except Exception as e:
            return ToolResult.failed(f"工具执行失败: {str(e)}")
```

超时时返回降级消息（如"指标查询超时，继续使用已有信息进行排查"），LLM 会基于已有证据继续推进，不会因单个工具超时导致整个排查流程中断。

### 示例：工具实现

```Python
import time


class QueryMetricsTool(Tool):

    def execute(self, parameters: Dict[str, Any]) -> ToolResult:
        # 模拟外部调用
        time.sleep(10)  # 故意超时
        return ToolResult.success({"qps": 100})

    def timeout_seconds(self) -> int:
        return 3
```

### 调用示例

```Python
executor = ToolExecutor()

tool = QueryMetricsTool()

result = executor.execute_with_timeout(
    tool,
    {"service_name": "order-service"}
)

print(result)
```

### 降级策略（关键设计）

当发生超时时，返回**明确可被 LLM 理解的降级信息**：

```Python
ToolResult.timed_out("指标查询超时，继续使用已有信息进行排查")
```

建议统一约定如下格式（增强可解释性）：

```Python
def timed_out_with_context(tool_name: str):
    return ToolResult.timed_out(
        f"{tool_name} 超时，继续基于已有证据进行排查"
    )
```

### 设计要点

1. **强隔离性**

- 每个工具调用独立 Future 

- 单点失败不影响整体流程 

2. **确定性超时控制**

- 超时时间由工具自身定义（`timeout_seconds()`） 

- 无“/”或模糊策略 

3. **优雅降级**

- 不抛异常给 Agent 

- 返回结构化结果供 LLM 继续推理 

4. **线程安全**

- 使用 `ThreadPoolExecutor` 控制并发 

- 可扩展为： 

    - 进程池（CPU 密集） 

    - asyncio（高并发 IO）

### 与 ReAct Agent 的协同

在 ReAct 循环中：

```Plain Text
LLM → 选择工具 → ToolExecutor(隔离执行) → 返回结果/超时降级 → LLM继续推理
```

即使某个工具超时：

- Agent **不会中断**

- LLM 会基于已有信息继续分析 

- 保证整体排查流程**稳定收敛**

## **AI权限安全保证**

> 该告警排查 Agent 仅拥有只读权限，不涉及任何变更操作（修改配置、重启服务、回滚代码等）。所有优化建议仅为文本输出，需人工二次确认后方可执行。Agent 无法访问数据库、无法调用写接口、无法修改运行中的系统配置。
> 
> 

在整个 AI 排查系统中，**安全性是第一优先级**。本系统从架构层面确保：**Agent 只能“看”和“分析”，不能“改”和“执行”**

### （1）权限边界（核心原则）

系统对 AI Agent 做了严格的能力限制：



### （2）工具层强制只读（技术约束）

在 Python 实现中，通过**工具接口设计**从源头限制权限：

```Python
from abc import ABC, abstractmethod
from typing import Dict, Any


class ReadOnlyTool(ABC):
    """
    所有工具必须继承该基类（只读约束）
    """

    @abstractmethod
    def execute(self, params: Dict[str, Any]) -> dict:
        pass

    def validate(self):
        """
        强制校验：禁止出现写操作意图
        """
        forbidden_keywords = ["delete", "update", "insert", "shutdown", "restart"]

        for keyword in forbidden_keywords:
            if keyword in self.__class__.__name__.lower():
                raise PermissionError(f"检测到潜在危险工具: {keyword}")
```

### （3）网络访问隔离（关键控制点）

Agent 所有外部访问必须经过**只读网关层**：

```Python
class ReadOnlyHttpClient:

    ALLOWED_METHODS = {"GET"}  # 只允许 GET

    def request(self, method: str, url: str, **kwargs):
        if method.upper() not in self.ALLOWED_METHODS:
            raise PermissionError(f"禁止使用 HTTP 方法: {method}")

        # 实际请求（示意）
        return self._safe_get(url, **kwargs)

    def _safe_get(self, url, **kwargs):
        # 这里可以接入内部 API 网关
        return {"status": "ok", "data": "..."}
```

关键点：

- 禁止 POST / PUT / DELETE 

- 所有 API 必须是“查询类接口” 

- 可接入公司 API Gateway 做二次鉴权 



### （4）数据访问隔离（数据库层）

Agent **不允许直连数据库**：

```Python
class MetricsService:

    def query_metrics(self, service_name: str):
        # ❌ 错误方式（禁止）
        # db.execute("UPDATE metrics ...")

        # ✅ 正确方式：调用只读 API
        return self._query_from_apm(service_name)

    def _query_from_apm(self, service_name):
        return {
            "qps": 120,
            "rt": 230
        }
```



### （5）输出安全（只提供建议，不执行）

Agent 的最终输出**必须是描述性文本，而不是指令执行**：

```Python
def build_safe_output(conclusion: str, suggestion: str) -> dict:
    return {
        "conclusion": conclusion,
        "suggestion": suggestion,
        "requires_human_confirmation": True  # 强制人工确认
    }
```

示例输出：

```Plain Text
问题原因：数据库连接池耗尽

修复建议：
1. 增加连接池大小
2. 排查慢 SQL
3. 优化事务范围

（该建议不会自动执行，请人工确认后操作）
```

### （6）Prompt 层约束（防止 LLM 越权）

在系统 Prompt 中加入**强约束指令**：

```Plain Text
SYSTEM_CONSTRAINT = """
你是一个只读排查助手，必须遵守以下规则：

1. 不允许执行任何修改操作
2. 不允许建议自动执行命令
3. 所有建议必须由人工执行
4. 不允许调用未授权工具
"""
```

拼接到最终 instruction：

```Plain Text
instruction = SYSTEM_CONSTRAINT + "\n\n" + dynamic_instruction
```



### （7）多层防护总结（关键）

系统采用 **五层安全机制**：

1. **工具层限制**

    - 只允许 ReadOnlyTool 

2. **执行层隔离**

    - ToolExecutor 不提供写能力 

3. **网络层限制**

    - 仅允许 GET 请求 

4. **数据层隔离**

    - 不直连 DB，只走只读服务 

5. **输出层控制**

    - 仅文本建议 \+ 人工确认 



# **五、幻觉控制与结论质量保障**

LLM 输出不稳定是落地过程中最大的风险点，我们从四个维度构建了幻觉控制体系。



## **规则格式校验（零 LLM 调用）**

第一轮检查直接检查 5 个必要章节是否存在，以及指标表格格式是否规范。这一步完全不调用 LLM，毫秒级完成。

**核心实现：**

```Python
import re
from dataclasses import dataclass
from typing import List


@dataclass
class ValidationResult:
    passed: bool
    errors: List[str]

    @staticmethod
    def ok():
        return ValidationResult(True, [])

    @staticmethod
    def fail(errors: List[str]):
        return ValidationResult(False, errors)
```

**格式校验器：**

```Python
class FormatValidator:

    REQUIRED_SECTIONS = [
        ["问题现象"],
        ["排查路径"],
        ["根因分析"],
        ["修复建议"],
        ["结论"]
    ]

    METRIC_TABLE_PATTERN = re.compile(r"\|\s*指标\s*\|\s*值\s*\|")

    def check_format(self, conclusion: str, has_metrics_query: bool) -> ValidationResult:
        missing_items = []

        # 1. 检查必要章节
        for keywords in self.REQUIRED_SECTIONS:
            found = any(keyword in conclusion for keyword in keywords)
            if not found:
                missing_items.append(f"缺少章节「{keywords[0]}」")

        # 2. 检查指标表格（仅当调用过 metrics）
        if has_metrics_query and not self.METRIC_TABLE_PATTERN.search(conclusion):
            missing_items.append("缺少指标数据表格")

        if missing_items:
            return ValidationResult.fail(missing_items)

        return ValidationResult.ok()
```



## **独立验收 Agent（内容质量审查）**

使用**独立 LLM**进行质量评估（与主 Agent 解耦），避免“自评偏差”。

检查项包括：

- 结论是否明确

- 核心判定是否合理

- 根因是否有工具证据

- 建议是否可执行。



## **多轮交叉验证**

不同工具的返回结果必须相互印证才能形成结论：queryLogs 与 queryTrace 交叉、queryLogs 与 queryMetrics 交叉、时间线一致性校验。



## **重试机制**

**核心目标：**

- 避免无限循环 

- 区分“格式问题”和“内容问题”

**重试策略：**

格式问题不消耗重试配额；内容问题最多重试 2 次；验收 Agent 异常时宽容通过。



# **六、排查过程可观测性**

排查过程不能是一个黑盒。我们需要让运维人员看到 AI 每一步在做什么。

## **文件系统日志**

每次排查在文件系统中创建独立目录（按事件 ID），LoggerInterceptor 和 ToolInterceptor 记录了所有 LLM 输入/输出和工具调用/返回：

```Plain Text
logs/evt-20260514153012345-001/
├── raw_alert.txt          *# 原始告警消息*
├── 00_RECEIVED.log        *# 接入记录*
├── 01_INVESTIGATION_START.log
├── 03_LLM_SYSTEM_PROMPT.log  *# 系统指令*
├── 04_LLM_USER_PROMPT.log    *# 告警信息*
├── 05_LLM_CALL_1.log         *# 第1次 LLM 调用*
├── 06_工具调用：日志分析.log   *# 日志分析工具结果*
├── 07_LLM_CALL_2.log         *# 第2次 LLM 调用*
├── 08_工具调用：指标查询.log
├── 09_LLM_FINAL_RESPONSE.log *# 最终结论*
├── 10_VALIDATION_START.log
├── 11_VALIDATION_PASS.log
└── 12_CONCLUSION.log
```



## **内存进度追踪**

EventProgressTracker 在内存中维护每个事件的实时状态（当前阶段、当前策略描述），前端通过 3 秒轮询获取进度更新。

![70xalp3A\.png](图片和附件/70xalp3A.png)



# **七、真实排查案例：效率网关超时**

下面以一次生产环境网关超时告警为例，完整展示 Troubleshooter 的排查过程。

**告警信息：**

```Plain Text
服务名: 效率网关
告警类型: 效率网关业务应用30s内接口异常告警
错误信息: 效率网关业务应用30s内接口异常告警，持续0分钟
严重级别: P4
环境: 生产环境
接口路径: /xxxx-admin/daemon/api/xxxx/xxxx/list
TraceID: 无（告警未携带 traceId）
告警时间: 2026-04-23 18:10:36
```



**AI 排查过程：**SupervisorAgent 在 4 分钟内完成了 3 次工具调用 \+ 1 轮验收修正，逐步逼近根因。第 1 次验收（未通过）：缺失必填字段，要求补全。第 2 次验收（通过）：LLM 补充了结构化字段，紧急程度为「观察」，置信度为「高」。

![lbUxXe2d\.png](图片和附件/lbUxXe2d.png)



**AI最终排查结论：**

```Plain Text
排查结论：
本次告警系 舆情管理端 服务底层 gorm-v2 数据库查询严重阻塞
引发 效率网关 30 秒硬性超时，经排查确认为特定多条件
过滤场景下的偶发性慢查询导致的链路中断。

紧急程度：观察
判定依据：告警窗口（30分钟）内仅触发 2 次 ERROR，服务整体
QPS/RT/错误率指标均处于正常静默状态，属偶发个案。

置信度：高
依据：分布式调用链完整还原了 99% 耗时集中于 gorm-v2 组件，
网关超时堆栈、响应式流中断机制与业务端多状态过滤 SQL 高度吻合。

根因：
舆情管理端 接口 /api/xxx/xxx/list 在处理
upgrade*_quality_*status IN (0,1,2,3,5) 多条件过滤 + 分页查询时，
底层 gorm-v2 数据库组件执行严重阻塞，耗时 29.99s，超过 效率网关 30s 超时阈值，触发 TimeoutException。


影响范围：
- 前端页面（public-xxx-system-fe）的舆情升级列表查询功能
- 30 分钟内 2 次请求失败
- 未引发级联故障，整体服务正常

处置建议：
1. 排查 舆情管理端 该接口的慢查询日志，确认多条件组合过滤是否缺失复合索引
2. 检查 效率网关该路由的 timeout 参数配置，补充 fallback 降级
3. 评估多状态组合查询的业务合理性，考虑异步查询或分批拉取
```

![aOjK49Mh\.png](图片和附件/aOjK49Mh.png)



**效果对比：**

- 整个排查过程从告警接入到输出结论耗时约 4 分钟（工具调用总计 88s \+ LLM 推理 \+ 验收）。

- 如果让人工来做，需要依次登录 APM 查链路、看监控、翻日志，保守估计需 10\~20 分钟。



# **八、技术难点与踩过的坑**

## **环境统一映射**

告警信息中的环境标识五花八门：「xxprd」「生产」「XX石」「prd」「xxprd\-proxy」实际上指的都是生产环境。而且日志平台和 APM 平台的环境代码还不一样。我们通过 EnvironmentProperties 集中管理了 5 套环境的别名映射：

```Properties
troubleshooter:  
  envs:    
    -aliases: [xxprd, xxprd-proxy, prd, 生产, xx石, xx石生产]      
      logEnv:XXPRD      
      metricEnv:xxprd-proxy    
    -aliases: [xxprd, xxprd-proxy, xx, xx生产]      
      logEnv:XXPRD      
      metricEnv:xxprd-proxy    
    *# ... 预发、测试等*
```

支持精确匹配 \+ 包含匹配，且在 tool 方法中直接使用告警事件中的环境字段，不让 LLM 自行映射——避免 LLM "翻译"环境名时出错。

## **LLM 调用 Round\-Robin 多 Key**

LLM 网关有频率限制，单个 API Key 在高频调用下会被限流。我们实现了 RoundRobinChatModel，支持配置多个 API Key，按事件 ID 哈希取模固定分配。同一个排查过程中的所有 LLM 调用使用同一个 Key，避免上下文切换。



# **九、效果与数据**

系统上线后，我们统计了从 2026\-04\-21 至 2026\-05\-14 的运行数据。

**运行概况：**

![2PrOj6K6\.png](图片和附件/2PrOj6K6.png)



**排查性能：**

![jlImudO8\.png](图片和附件/jlImudO8.png)



**效率对比：**

![enXjFSMx\.png](图片和附件/enXjFSMx.png)



**结论质量：**验收首次通过率：约 60%；验收二次通过率：约 38%；验收耗尽兜底率：约 2%。

# **十、后续迭代方向**

当前版本还有一些设计上的取舍，按优先级规划：

- **多 Agent 并行排查：**日志查询和指标查询可以并行执行，即把原来的“工具”升级为“具备推理能力的子 Agent”；

    - **为什么会有这个需求：**
    在实际排查过程中，日志查询和指标查询通常是两个**相互独立的 IO 密集型操作**，串行执行会显著增加整体排查耗时（尤其在外部系统响应较慢时）；通过并行执行可以充分利用等待时间，缩短端到端延迟，同时让 LLM 更早获得多源数据，加快推理收敛。

    - **多出来的 Agent 是哪些？**

        - **\(1\) LogAnalysisAgent（日志分析 Agent）**

            - 原来：`queryLogs`（工具） 

            - 现在：**独立 Agent**

            - 能力： 

                - 查询日志 

                - 自己做初步分析（异常聚类、错误归因） 

                - 输出“日志侧结论” 

        - **\(2\) MetricsAnalysisAgent（指标分析 Agent）**

            - 原来：`queryMetrics`（工具） 

            - 现在：**独立 Agent**

            - 能力： 

                - 查询指标 

                - 判断 QPS/RT/CPU/GC 是否异常 

                - 输出“指标侧结论” 

        - **\(3\)（可选）TraceAnalysisAgent（链路分析 Agent）**

            - 原来：`queryTrace`

            - 现在：**独立 Agent**

            - 能力： 

                - 分析调用链 

                - 定位慢节点 / 异常节点 

        - **\(4\) SupervisorAgent（仍然存在）**

            - 角色变化： 

                - 从“自己查 \+ 自己想” 

                - 变成 → **调度 \+ 汇总 \+ 决策**

        - **\(5\) ConclusionValidationAgent（不变）**

            - 仍然是： **独立验收 Agent**

    - **前后对比：**

        - 原来（单 Agent）：工具不会思考

            ```Python
            SupervisorAgent
               ├── queryLogs（工具）
               ├── queryMetrics（工具）
               └── queryTrace（工具）
            ```

        - 现在（多 Agent 并行）：每个子 Agent **都有 LLM \+ 推理能力**

            ```Python
            SupervisorAgent
               ├── LogAnalysisAgent        （会思考）
               ├── MetricsAnalysisAgent    （会思考）
               ├── TraceAnalysisAgent      （会思考）
               └── ConclusionValidationAgent
            ```

    - **实现后的Agent 关系图：**

        ```Python
        ┌────────────────────────────┐
                            │     SupervisorAgent        │
                            │ (ReAct 主控决策 Agent)     │
                            └────────────┬───────────────┘
                                         │
                         ┌───────────────┴───────────────┐
                         │                               │
                ┌────────▼────────┐            ┌────────▼────────┐
                │  日志分析子流程  │            │  指标分析子流程  │
                │ (queryLogs Tool)│            │(queryMetrics Tool)│
                └────────┬────────┘            └────────┬────────┘
                         │                               │
                         │ (并行执行，IO隔离)             │
                         └───────────────┬───────────────┘
                                         │
                            ┌────────────▼────────────┐
                            │   ToolExecutor 层        │
                            │ (线程池 + 超时控制)      │
                            └────────────┬────────────┘
                                         │
                            ┌────────────▼────────────┐
                            │   多源数据汇总结果       │
                            └────────────┬────────────┘
                                         │
                            ┌────────────▼────────────┐
                            │ SupervisorAgent 推理输出 │
                            └────────────┬────────────┘
                                         │
                            ┌────────────▼────────────┐
                            │ ConclusionValidationAgent│
                            │   (独立验收 Agent)       │
                            └────────────┬────────────┘
                                         │
                             ┌───────────▼───────────┐
                             │ 最终排查结论（输出）   │
                             └───────────────────────┘
        ```

- **指纹知识库：**实现秒级匹配已知问题；

- **向量语义检索：**实现语义级相似问题检索；

- **跨服务关联分析：**识别级联故障；

- **自动处置能力：**从"排查\+建议"升级到"排查\+自动修复"。



Troubleshooter 不是要替代运维人员，而是把"登录多个平台、切换不同入口、凭经验猜方向"这种机械操作交给 AI，让运维人员专注于需要判断力和创造力的决策。



