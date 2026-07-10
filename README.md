# Troubleshooter — 智能告警排查系统（面试演示版）

基于 LLM Agent 的告警自动排查演示项目，架构边界见 `PLAN.md`、`ARCHITECTURE.md`、`ASSUMPTIONS.md`。

> **说明**：原规划裁剪了前端 UI；当前仓库已新增 **Vue 3 前端** 与最小 FastAPI 后端，用于演示场景一键排查与结果展示。

## 当前阶段

| 阶段 | 状态 | 内容 |
|-----|------|------|
| 1 | ✅ 完成 | 规划文档 |
| 2 | ✅ 完成 | 工程骨架、领域模型、配置、基础测试 |
| 3 | ✅ 完成 | Provider、ReadOnlyTool、ToolExecutor |
| 4 | 🔄 进行中 | 环境/Mock 场景、策略加载 |
| 前端 + API | ✅ 可用 | Vue 3 页面 + FastAPI 同步排查接口 |

## 环境要求

- Python 3.11+
- Node.js 18+（前端）

## 快速开始

### 后端

```bash
make install
make test
make api
```

API 文档：http://127.0.0.1:8000/docs

### 前端

```bash
make frontend-install
make frontend-dev
```

浏览器访问：http://127.0.0.1:5173

Vite 开发服务器已将 `/api`、`/health` 代理到 `http://127.0.0.1:8000`。

## 页面

| 路由 | 功能 |
|------|------|
| `/` | 概览与 API 状态 |
| `/demo` | 4 个内置演示场景，一键排查 |
| `/submit` | 手动提交告警 |
| `/investigations` | 排查记录列表 |
| `/investigations/:id` | Timeline、Tool 结果、排查报告 |

## 配置

- 环境变量前缀：`TROUBLESHOOTER_`
- 示例见 `.env.example`
- YAML 配置目录：`configs/`

## 质量检查

```bash
make check   # ruff + format + mypy + pytest
```
