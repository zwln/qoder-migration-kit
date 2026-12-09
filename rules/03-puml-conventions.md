# PUML 输出规范

> 生成时序图时必须遵守本规范。格式可参考 `.qoder/rules/04-golden-sample.md` 的黄金样例。

## 生成流程（必须两步走）

1. **先输出结构化 IR（JSON）**，作为中间产物。IR 的完整字段定义、枚举字典、约束规则见 `docs/IR-Schema.md`，必须严格遵循其结构。IR 顶层包含：
   - `interface`（入口 + 归属决策 + 置信度 + 依据）
   - `participants`（id / name / service / layer / kind / boundary / 源码引用）
   - `messages`（seq / from / to / method / dataAccess / boundary / note）
   - `transactions`（事务边界）、`crosscutting`（横切逻辑）
   - `reuseSuggestions`（复用建议）、`testPoints`（测试要点）、`uncertainties`（待确认）
2. **再按 IR 渲染 PUML**，并执行 `02-cola-architecture.md` 的自检清单与 `docs/IR-Schema.md` 第 5 节的约束规则。

## PUML 结构要求

- 用 `box` 按服务分组 participant。
- participant 别名统一 `OC` / `OA` / `OD` / `OR` / `IF` 这类简短风格，或可读别名。
- 消息标注方法名 + 关键入参；DB 访问在箭头后注释表名与事务边界。
- 跨服务调用、事务、幂等、权限等用 `note over` 显式标注。

## 输出文件约定

- 时序图写入 `docs/puml/<接口名>.puml`。
- IR 写入 `docs/puml/<接口名>.ir.json`（便于回归与评审对照）。

## 命名

- 文件名用单体接口名（kebab-case），如 `create-order.puml`。
- 图标题 `title <接口名> <一句话业务描述>（<服务名>）`。
