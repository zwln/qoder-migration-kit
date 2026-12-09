# ① IR → PUML 确定性渲染器（render_puml.py）

> 本渲染器是方案的**核心落地件**：AI 只产出 IR（JSON），PUML 由本脚本确定性生成，格式永不出错。
> 脚本：`qoder-migration-kit/tools/render_puml.py`（仅 Python 3 标准库，零依赖）。

---

## 1. 为什么需要它

| 方式 | 问题 |
|------|------|
| AI 直接写 PUML | 语法/格式易错，规范靠 prompt 约束，不可靠 |
| **本渲染器** | IR 是结构化数据，PUML 格式由代码保证，100% 确定 |

---

## 2. 用法

```bash
# 渲染单个 IR（输出到同目录同名 .puml）
python tools/render_puml.py docs/puml/create-order.ir.json

# 指定输出路径
python tools/render_puml.py docs/puml/create-order.ir.json docs/puml/create-order.puml
```

输入是 `docs/IR-Schema.md` 定义的 migration-ir v1.0 JSON。

---

## 3. 渲染规则映射表

| IR 字段 | PUML 输出 |
|---------|----------|
| `interface.entry.methodName` + `target.service` | `title <method>（<service>）` |
| `participants[kind=actor]` | `actor "<name>" as <id>` |
| `participants` 按 `service` 分组 | `box "<service>" ... end box` |
| `participants.layer` + `boundary` | `participant "<name> (<layer>[, <BOUNDARY>])" as <id>` |
| `messages.type=sync` | `<from> -> <to> : <method>` + `activate <to>` |
| `messages.type=return` | `deactivate <top>` + `<from> --> <to> : <method>` |
| `messages.type=async` | `<from> ->> <to> : <method>` + `activate <to>` |
| `messages.type=self` | `<from> -> <from> : <method>` |
| `messages.dataAccess` | 消息尾部注释 `// <table> <operation>` |
| `messages.branch` | 消息尾部注释 `[<kind>] <condition>`（v1.0 限制，见第 5 节） |
| `messages.note` | `note right : <note>` |
| `transactions` | `note over <participantIds> : [事务 <type>] <note>` |
| `crosscutting` | `note over <scope> : [<type>] <detail>` |

---

## 4. activate / deactivate 规则

- 每条 `sync` / `async` 消息后 `activate` 目标参与者，并压栈。
- 每条 `return` 消息前 `deactivate` 栈顶参与者（后进先出，与调用配对）。
- 渲染结束做防御性收尾，未闭合的 activate 全部 deactivate。

> 因此 IR 里**不必**手写 activate/deactivate，只要按 `sync` 与 `return` 正确标注消息类型即可。

---

## 5. v1.0 已知限制

1. **分支不渲染为 PlantUML fragment**：`messages.branch`（alt/opt/loop）目前渲染为消息右侧注释，而非 `alt ... end` 块。原因是 v1.0 的 `branch` 挂在单条消息上，无法表达"多条消息组成一个分支块"。
   - 计划在 IR v2.0 引入 `group`（消息分组）结构后，支持真正的 `alt`/`loop` fragment。
2. **不校验约束规则**：本渲染器只负责"渲染"，不负责"校验"。COLA 依赖方向、引用完整性等校验规则（见 `docs/IR-Schema.md` 第 5 节）应放在独立校验器（可后续实现，或暂由 `/migrate:review` 人工/模型自检兜底）。
3. **crosscutting.scope 建议填 participant.id**：若填 message.seq，渲染的 `note over` 可能不准确，建议统一用 participant.id。

---

## 6. 与 Qoder 集成

1. **CLI 方式（推荐先用）**：`/migrate:puml` 命令要求 AI 先生成 `.ir.json`，再执行本脚本渲染，禁止 AI 手写 PUML。
2. **MCP 方式（进阶）**：将本脚本封装为 MCP 工具，让 AI 直接调用：

   ```bash
   qoderclicn mcp add puml-renderer -- python tools/render_puml.py
   ```

   封装后 AI 在生成 IR 后可调用 `mcp__puml_renderer__*` 完成渲染（需额外适配 MCP 协议，见第 7 节）。

---

## 7. 封装为 MCP 工具（进阶，可选）

若希望渲染器以 MCP 工具形态被 AI 直接调用，建议用 `mcp` Python SDK 包一层（引入一个依赖），暴露 `render_puml(ir_json: str) -> str` 方法。CLI 脚本保持零依赖，MCP 适配层单独一个文件，避免影响离线环境。

> 现阶段**优先用 CLI 方式**跑通闭环，MCP 封装等需要频繁批量渲染时再做。
