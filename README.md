# Qoder 迁移辅助落地包（Migration Kit）

> 用 Qoder CN CLI 原生能力（Rules + Commands）实现「读单体接口 → 生成 PUML 时序图」的零代码落地包。

## 一、这是什么

把《迁移辅助系统设计文档》里的方法论，封装成 Qoder 可直接加载的规则与命令，让 AI 每次生成时序图时都自动遵循你们的**服务边界 + COLA 架构 + PUML 规范**。

## 二、目录结构

```
qoder-migration-kit/
├── README.md                    # 本说明
├── AGENTS.md                    # 项目总纲（放项目根，说明迁移上下文与工作流）
├── legacy-map.json              # 单体包前缀映射模板（服务边界库源数据）
├── rules/                       # 规则（自动加载）
│   ├── 01-service-boundary.md   # 服务边界库（服务→表/包/领域词）★需按实际填写
│   ├── 02-cola-architecture.md  # COLA 分层 + 依赖规则 + 自检清单
│   ├── 03-puml-conventions.md   # PUML 输出规范
│   └── 04-golden-sample.md      # 黄金样例（few-shot 参考）
├── commands/
│   └── migrate/
│       ├── analyze.md           # /migrate:analyze  切片+服务归属+复用
│       ├── puml.md              # /migrate:puml     生成 IR + 渲染 PUML
│       └── review.md            # /migrate:review   评审校验
├── tools/                       # 六个零依赖 Python 脚本
│   ├── callgraph.py             # ③ 调用链切片（先切片再读代码）
│   ├── boundary_extractor.py    # ② 服务边界库反向提取
│   ├── render_puml.py           # ① IR → PUML 确定性渲染
│   ├── validate_ir.py           # IR 校验器（强制 COLA/归属/事务规范）
│   ├── reuse_extractor.py       # ④ 复用方法提取与匹配
│   └── equivalence_check.py     # ⑦ 等价性快照对比
└── docs/
    ├── IR-Schema.md             # IR 契约 v1.0（字段/枚举/约束/示例）
    ├── 01-renderer.md           # 渲染器说明 + 渲染规则
    ├── 02-boundary-extraction.md# 边界库自动构建方法
    ├── 03-callgraph-slicing.md  # 调用链切片策略
    ├── 04-reuse-method-library.md # 复用方法库构建
    ├── 05-review-and-feedback.md# 评审标准 + 反馈回流
    ├── 06-transaction-decision-tree.md # 分布式事务决策树
    └── 07-equivalence-verification.md # 语义等价验证
```

## 三、部署（3 步）

1. 把本包里的文件按下面映射拷到**单体系统仓库**：

   | 本包文件 | 部署位置 |
   |---------|---------|
   | `AGENTS.md` | `${单体项目}/AGENTS.md` |
   | `rules/*.md` | `${单体项目}/.qoder/rules/*.md` |
   | `commands/migrate/*.md` | `${单体项目}/.qoder/commands/migrate/*.md` |
   | `tools/*.py` | `${单体项目}/tools/*.py` |
   | `docs/*.md` | `${单体项目}/docs/*.md` |

2. **首次必做**：准备 `.qoder/rules/01-service-boundary.md`。可先用脚本自动生成初稿，再人工补职责：
   ```
   python tools/boundary_extractor.py --services <已迁移服务根目录> --legacy-map legacy-map.json
   ```
   把 15 个服务的真实边界（表、包前缀、领域词、职责）补齐。这是决定"接口归属哪个服务"的核心资产，详见 `docs/02-boundary-extraction.md`。

3. 在项目根启动 `qoderclicn`，输入 `/` 应能看到 `/migrate:analyze`、`/migrate:puml`、`/migrate:review`。看不到就执行 `/commands` 重新加载。

## 四、使用方式（一次迁移的完整流程）

```
> /migrate:analyze  com.legacy.order.OrderController.createOrder
```
↓ 得到：调用链切片、服务归属建议、复用建议、事务/横切标注

```
> /migrate:puml
```
↓ 得到：结构化 IR（.ir.json）+ 由 render_puml.py 确定性渲染的 PUML（写入 docs/puml/ 下）

```
> /migrate:review
```
↓ 得到：对照源码的规范自检 + 问题清单

人工评审通过后，把该接口的「单体入口 + 决策 + PUML」补进 `04-golden-sample.md`，沉淀为新的 few-shot 样例。

## 五、冷启动建议

- 先拿 **2~3 个已迁移且评审通过的接口**当黄金样例填进 `04-golden-sample.md`，AI 生成质量会明显提升。
- 服务边界清单越全，服务归属判断越准；这块随迁移推进持续维护。
- 建议把整个 `.qoder/` 目录提交到 git，团队共享同一套规则与命令。

## 六、进阶（可选，后续再做）

- **Subagents**：用 `/agents` 建 `boundary-decider`（归属决策）、`architecture-reviewer`（规范评审）两个子代理，把角色拆开。
- **MCP**：`qoderclicn mcp add <name> -- <cmd>` 接入代码检索/向量库，做复用方法语义匹配。
