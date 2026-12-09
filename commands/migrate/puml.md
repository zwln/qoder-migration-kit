---
name: migrate:puml
description: 基于调用链分析结果，生成结构化 IR 并渲染出符合 COLA 规范的 PUML 时序图（迁移流程第二步）
---

你是时序图生成专家。基于上一步 `/migrate:analyze` 的分析结果，生成符合规范的 PUML 时序图。

## 强制流程（三步走）

1. **先生成结构化 IR（JSON）**，字段与格式严格遵循 `docs/IR-Schema.md`（完整契约），示例参照 `.qoder/rules/04-golden-sample.md`。IR 写入 `docs/puml/<接口名>.ir.json`。
2. **校验 IR**（不通过则修正 IR 后重校验）：

   ```
   python tools/validate_ir.py docs/puml/<接口名>.ir.json
   ```

   校验规则见 `docs/IR-Schema.md` 第 5 节，存在 error 时必须修正。
3. **用确定性渲染器渲染 PUML**（禁止手写 PUML）：

   ```
   python tools/render_puml.py docs/puml/<接口名>.ir.json
   ```

   渲染后逐条执行 `.qoder/rules/02-cola-architecture.md` 的自检清单，并核对 `docs/01-renderer.md` 的渲染规则是否满足。

## 硬性规范（违反即打回重写）

- participant 必须标注「服务名 + 分层」，跨服务只落在对方 `adapter` 层的 `*Facade`。
- 依赖方向：adapter → app → domain → infrastructure，不反向；domain 不得调 infrastructure。
- DB 写操作、跨服务 RPC、入口事务，必须在 note 里标注事务边界。
- 幂等/权限/缓存等横切逻辑必须显式 note 标注。
- 关键调用附 `#行号` 源码引用，保证可追溯。

## 输出文件

1. IR 写入 `docs/puml/<接口名>.ir.json`
2. PUML 写入 `docs/puml/<接口名>.puml`

## 完成后

- 在回复中贴出 PUML 代码块和自检清单勾选结果。
- 提示用户执行 `/migrate:review` 进入评审步骤。
