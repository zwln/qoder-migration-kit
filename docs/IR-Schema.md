# 迁移辅助系统 IR 契约（v1.0）

> IR（Intermediate Representation，结构化中间表示）是 AI 的**唯一输出契约**，也是校验器与 PUML 渲染器的唯一输入。
> AI 不直接写 PUML 文本，而是产出本契约定义的 JSON；PUML 由渲染器据此确定性生成，规范由校验器据此校验。

---

## 1. 为什么用 IR

| 问题 | IR 如何解决 |
|------|------------|
| PUML 语法/格式易写错 | 格式交给渲染器，AI 只管结构化数据 |
| 架构规范靠人肉眼查 | 校验器按 IR 的字段与约束规则编程校验 |
| 无法追溯 | 每个 participant/message 带 `sourceRef` 源码引用 |
| 无法回归比对 | IR 落盘为 `.ir.json`，可 diff、可重渲染 |

---

## 2. 顶层结构

```json
{
  "schema": "migration-ir",
  "version": "1.0",
  "meta": { },
  "interface": { },
  "participants": [ ],
  "messages": [ ],
  "transactions": [ ],
  "crosscutting": [ ],
  "reuseSuggestions": [ ],
  "testPoints": [ ],
  "uncertainties": [ ]
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `schema` | string | 是 | 固定值 `"migration-ir"` |
| `version` | string | 是 | 契约版本，当前 `"1.0"` |
| `meta` | object | 是 | 生成元信息 |
| `interface` | object | 是 | 单体接口入口 + 目标归属决策 |
| `participants` | array | 是 | 参与者（服务 + 分层） |
| `messages` | array | 是 | 调用序列 |
| `transactions` | array | 否 | 事务边界 |
| `crosscutting` | array | 否 | 横切逻辑 |
| `reuseSuggestions` | array | 否 | 复用建议 |
| `testPoints` | array | 否 | 测试要点 |
| `uncertainties` | array | 否 | 待人工确认项 |

---

## 3. 字段定义

### 3.1 `meta`（生成元信息）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `generatedBy` | string | 是 | 生成来源，如 `"qoder /migrate:puml"` |
| `generatedAt` | string | 是 | ISO8601 时间，如 `"2026-12-09T21:30:00+08:00"` |
| `sourceInterface` | string | 是 | 单体入口，如 `"com.legacy.order.OrderController#createOrder"` |
| `model` | string | 否 | 生成所用模型 |

### 3.2 `interface`（入口 + 归属决策）

```json
{
  "entry": {
    "className": "com.legacy.order.OrderController",
    "methodName": "createOrder",
    "signature": "Response createOrder(CreateOrderCmd cmd)",
    "sourceRef": "OrderController.java#L120",
    "entryType": "Controller"
  },
  "target": {
    "service": "order-service",
    "layer": "adapter",
    "entryComponent": "OrderController"
  },
  "confidence": 0.95,
  "rationale": ["表 t_order 命中 order-service", "包 com.legacy.order 命中"]
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `entry.className` | string | 是 | 单体入口全限定类名 |
| `entry.methodName` | string | 是 | 入口方法名 |
| `entry.signature` | string | 否 | 完整方法签名 |
| `entry.sourceRef` | string | 是 | 源码位置 `文件#行号` |
| `entry.entryType` | enum | 是 | `Controller` / `Service` / `MessageHandler` / `ScheduledTask` / `Other` |
| `target.service` | string | 是 | 建议归属服务 |
| `target.layer` | enum | 是 | 新系统入口分层（`adapter` / `app`） |
| `target.entryComponent` | string | 否 | 新系统入口组件名 |
| `confidence` | number | 是 | 归属置信度 `0~1`，`<0.8` 须进 `uncertainties` |
| `rationale` | array | 是 | 归属依据（逐条证据） |

### 3.3 `participants`（参与者）

```json
{
  "id": "OA",
  "name": "OrderAppService",
  "service": "order-service",
  "layer": "app",
  "kind": "appService",
  "boundary": "local",
  "sourceRef": "OrderServiceImpl.java#L88",
  "reuse": {
    "reuseType": "adapt",
    "targetClass": "OrderAppService",
    "similarity": 0.9
  },
  "isExternalSystem": false
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 唯一标识（如 `OC`/`OA`/`OD`），被 `messages.from/to` 引用 |
| `name` | string | 是 | 类/组件名 |
| `service` | string | 是 | 归属服务；外部系统填 `"external"` |
| `layer` | enum | 是 | `adapter` / `app` / `domain` / `infrastructure` / `external` |
| `kind` | enum | 是 | 见下方 `kind` 字典 |
| `boundary` | enum | 是 | `local` / `rpc` / `mq` / `db` / `external` |
| `sourceRef` | string | 否 | 单体源码 `文件#行号` |
| `reuse.reuseType` | enum | 否 | `direct`(直接复用) / `adapt`(适配) / `new`(新建) |
| `reuse.targetClass` | string | 否 | 可复用的已迁移类 |
| `reuse.similarity` | number | 否 | 复用相似度 `0~1` |
| `isExternalSystem` | boolean | 否 | 是否第三方/外部系统 |

### 3.4 `messages`（调用序列）

```json
{
  "seq": 3,
  "from": "OD",
  "to": "OR",
  "type": "sync",
  "method": "save(Order order)",
  "sourceRef": "OrderDomainService.java#L55",
  "branch": { "kind": "opt", "condition": "if 库存充足" },
  "dataAccess": { "table": "t_order", "operation": "insert", "transaction": "tx-1" },
  "boundary": "local",
  "note": "订单落库"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `seq` | int | 是 | 序号，从 1 递增 |
| `from` | string | 是 | 必须 ∈ `participants.id` |
| `to` | string | 是 | 必须 ∈ `participants.id` |
| `type` | enum | 是 | `sync`(同步) / `async`(异步) / `return`(返回) / `self`(自调用) |
| `method` | string | 是 | 方法名 + 关键入参 |
| `sourceRef` | string | 否 | 单体源码 `文件#行号` |
| `branch.kind` | enum | 否 | `alt` / `opt` / `loop` |
| `branch.condition` | string | 否 | 分支/循环条件描述 |
| `dataAccess.table` | string | 否 | 访问的数据表 |
| `dataAccess.operation` | enum | 否 | `insert` / `update` / `delete` / `select` |
| `dataAccess.transaction` | string | 否 | 必须 ∈ `transactions.id` |
| `boundary` | enum | 否 | 覆盖参与者级 boundary，跨服务调用填 `rpc`/`mq` |
| `note` | string | 否 | 补充说明（会渲染为 PUML note） |

### 3.5 `transactions`（事务边界）

```json
{
  "id": "tx-1",
  "scope": "order-service",
  "type": "local",
  "entry": "OA.createOrder",
  "participantIds": ["OA", "OD", "OR"],
  "crossService": false,
  "note": "入口 @Transactional；若扣库存 RPC 纳入则需降级为最终一致"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 唯一标识 |
| `scope` | string | 是 | 事务所在服务 |
| `type` | enum | 是 | `local` / `distributed` / `saga` / `tcc` / `eventual` |
| `entry` | string | 否 | 事务起点（participantId.method） |
| `participantIds` | array | 否 | 事务覆盖的参与者 id 列表 |
| `crossService` | boolean | 是 | 是否跨服务 |
| `note` | string | 否 | 事务处理说明 |

### 3.6 `crosscutting`（横切逻辑）

```json
{
  "type": "idempotent",
  "detail": "幂等键 orderNo",
  "scope": "OA",
  "implementation": "基于 orderNo 唯一约束 + 查重"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | enum | 是 | `transaction` / `authorization` / `idempotent` / `cache` / `rateLimit` / `logging` / `multiTenant` / `validation` / `retry` |
| `detail` | string | 是 | 横切逻辑描述 |
| `scope` | string | 否 | 作用到的 participant.id / message.seq |
| `implementation` | string | 否 | 迁移到新系统时的实现建议 |

### 3.7 `reuseSuggestions`（复用建议）

```json
{
  "id": "RU-1",
  "sourceMethod": "checkStock",
  "sourceRef": "StockServiceImpl.java#L210",
  "target": {
    "service": "inventory-service",
    "class": "InventoryService",
    "method": "checkStock(String sku, int qty)"
  },
  "matchType": "semantic",
  "similarity": 0.93,
  "evidence": "方法名+入参高度一致；业务均为库存充足校验",
  "action": "direct-reuse"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 唯一标识 |
| `sourceMethod` | string | 是 | 单体方法名 |
| `sourceRef` | string | 否 | 单体源码 `文件#行号` |
| `target.service` | string | 是 | 目标服务 |
| `target.class` | string | 是 | 目标类 |
| `target.method` | string | 是 | 目标方法签名 |
| `matchType` | enum | 是 | `signature`(结构化) / `semantic`(语义) |
| `similarity` | number | 是 | 相似度 `0~1` |
| `evidence` | string | 否 | 判定依据 |
| `action` | enum | 是 | `direct-reuse` / `adapt` / `rewrite` |

### 3.8 `testPoints`（测试要点）

```json
{
  "id": "TP-1",
  "scenario": "正常下单主流程",
  "precondition": "商品有库存，用户已登录",
  "input": { "sku": "A001", "qty": 2 },
  "steps": ["创建订单", "锁定库存"],
  "expected": "订单创建成功，库存扣减 2",
  "dbAssertions": [
    { "table": "t_order", "condition": "status = CREATED" },
    { "table": "t_inventory", "condition": "stock 减少 2" }
  ]
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 唯一标识 |
| `scenario` | string | 是 | 场景名 |
| `precondition` | string | 否 | 前置条件 |
| `input` | object | 否 | 关键入参 |
| `steps` | array | 否 | 关键步骤 |
| `expected` | string | 是 | 预期结果 |
| `dbAssertions` | array | 否 | DB 快照断言（`table` + `condition`） |

### 3.9 `uncertainties`（待人工确认）

```json
{
  "id": "U-1",
  "type": "transaction",
  "location": "StockServiceImpl.java#L210",
  "description": "扣库存同时访问订单表和库存表，是否拆分需人工确认",
  "suggestedResolution": "扣库存走 inventory-service RPC，订单侧只记状态"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 唯一标识 |
| `type` | enum | 是 | `placement` / `boundary` / `logic` / `transaction` |
| `location` | string | 否 | 相关源码位置 |
| `description` | string | 是 | 不确定点描述 |
| `suggestedResolution` | string | 否 | 建议处理方式 |

---

## 4. 枚举字典（汇总）

| 字段 | 允许值 |
|------|--------|
| `entryType` | `Controller`, `Service`, `MessageHandler`, `ScheduledTask`, `Other` |
| `layer` | `adapter`, `app`, `domain`, `infrastructure`, `external` |
| `kind` | `actor`, `controller`, `appService`, `domainService`, `aggregate`, `repository`, `facade`, `externalSystem`, `queue` |
| `boundary` | `local`, `rpc`, `mq`, `db`, `external` |
| `reuseType` | `direct`, `adapt`, `new` |
| `message.type` | `sync`, `async`, `return`, `self` |
| `branch.kind` | `alt`, `opt`, `loop` |
| `dataAccess.operation` | `insert`, `update`, `delete`, `select` |
| `transaction.type` | `local`, `distributed`, `saga`, `tcc`, `eventual` |
| `crosscutting.type` | `transaction`, `authorization`, `idempotent`, `cache`, `rateLimit`, `logging`, `multiTenant`, `validation`, `retry` |
| `matchType` | `signature`, `semantic` |
| `reuse.action` | `direct-reuse`, `adapt`, `rewrite` |
| `uncertainty.type` | `placement`, `boundary`, `logic`, `transaction` |

---

## 5. 约束与校验规则（校验器逻辑）

> 已由 `tools/validate_ir.py` 实现：规则 1~7、10、11 默认启用；规则 8、9 需 `--boundary` 传入服务边界数据。

以下规则既可用于 Qoder 自检清单，也可作为编写代码校验器的规格。

### 5.1 结构约束（可编程校验）

1. **引用完整性**：`messages.from`、`messages.to` 必须 ∈ `participants.id`。
2. **引用完整性**：`messages.dataAccess.transaction` 必须 ∈ `transactions.id`。
3. **唯一性**：`participants.id`、`transactions.id`、`reuseSuggestions.id`、`testPoints.id`、`uncertainties.id` 各自唯一。
4. **序号连续**：`messages.seq` 从 1 递增，无重复、无跳号。
5. **置信度**：`interface.confidence < 0.8` 时，必须存在对应 `uncertainties` 项。

### 5.2 架构约束（COLA，违规即不合格）

6. **分层依赖方向**（同服务内）：允许 `adapter→app`、`app→domain`、`domain→domain`、`domain→infrastructure`、`app→infrastructure`(仅端口实现)；禁止 `domain→infrastructure` 之外的反向调用，禁止 `adapter→domain` 越层、禁止 `infrastructure→app/domain` 反向。
7. **跨服务调用**（`boundary=rpc|mq`）：目标 participant 的 `layer` 必须为 `adapter`（`*Facade`），且 `target.service ≠ source.service`。
8. **服务归属一致性**：`participants.service` 必须 ∈ 服务边界库（`01-service-boundary.md`），或为 `external`。
9. **DB 归属**：`dataAccess.table` 的归属服务须与调用方 participant 的 `service` 一致；不一致须出现在 `uncertainties`。

### 5.3 完整性约束

10. 有 `transactions` 时，事务覆盖的 `dataAccess` 必须通过 `transaction` 字段回指。
11. 所有 `crosscutting` 必须在对应 `messages.note` 或独立 note 中体现（渲染时输出）。

---

## 6. 完整示例（createOrder）

```json
{
  "schema": "migration-ir",
  "version": "1.0",
  "meta": {
    "generatedBy": "qoder /migrate:puml",
    "generatedAt": "2026-12-09T21:30:00+08:00",
    "sourceInterface": "com.legacy.order.OrderController#createOrder",
    "model": "qwen-max"
  },
  "interface": {
    "entry": {
      "className": "com.legacy.order.OrderController",
      "methodName": "createOrder",
      "signature": "Response createOrder(CreateOrderCmd cmd)",
      "sourceRef": "OrderController.java#L120",
      "entryType": "Controller"
    },
    "target": {
      "service": "order-service",
      "layer": "adapter",
      "entryComponent": "OrderController"
    },
    "confidence": 0.95,
    "rationale": ["表 t_order 命中 order-service", "包 com.legacy.order 命中"]
  },
  "participants": [
    { "id": "OC", "name": "OrderController", "service": "order-service", "layer": "adapter", "kind": "controller", "boundary": "local", "sourceRef": "OrderController.java#L120", "reuse": { "reuseType": "new" } },
    { "id": "OA", "name": "OrderAppService", "service": "order-service", "layer": "app", "kind": "appService", "boundary": "local", "sourceRef": "OrderServiceImpl.java#L88", "reuse": { "reuseType": "adapt", "targetClass": "OrderAppService", "similarity": 0.9 } },
    { "id": "OD", "name": "OrderDomainService", "service": "order-service", "layer": "domain", "kind": "domainService", "boundary": "local", "reuse": { "reuseType": "new" } },
    { "id": "OR", "name": "OrderRepository", "service": "order-service", "layer": "infrastructure", "kind": "repository", "boundary": "local", "reuse": { "reuseType": "adapt", "targetClass": "OrderRepository" } },
    { "id": "IF", "name": "InventoryFacade", "service": "inventory-service", "layer": "adapter", "kind": "facade", "boundary": "rpc", "reuse": { "reuseType": "direct", "targetClass": "InventoryFacade", "similarity": 0.95 } }
  ],
  "messages": [
    { "seq": 1, "from": "OC", "to": "OA", "type": "sync", "method": "createOrder(CreateOrderCmd)", "sourceRef": "OrderServiceImpl.java#L88", "boundary": "local" },
    { "seq": 2, "from": "OA", "to": "OD", "type": "sync", "method": "validateAndCreate()", "boundary": "local", "note": "领域校验 + 创建" },
    { "seq": 3, "from": "OD", "to": "OR", "type": "sync", "method": "save(Order)", "sourceRef": "OrderDomainService.java#L55", "dataAccess": { "table": "t_order", "operation": "insert", "transaction": "tx-1" }, "boundary": "local", "note": "订单落库" },
    { "seq": 4, "from": "OA", "to": "IF", "type": "sync", "method": "deductStock(sku, qty)", "boundary": "rpc", "note": "跨服务扣库存" }
  ],
  "transactions": [
    { "id": "tx-1", "scope": "order-service", "type": "local", "entry": "OA.createOrder", "participantIds": ["OA", "OD", "OR"], "crossService": false, "note": "入口 @Transactional；扣库存 RPC 需降级为最终一致" }
  ],
  "crosscutting": [
    { "type": "transaction", "detail": "入口 @Transactional，含跨服务 RPC", "scope": "OA", "implementation": "本地事务 + 最终一致" },
    { "type": "idempotent", "detail": "幂等键 orderNo", "scope": "OA", "implementation": "orderNo 唯一约束 + 查重" },
    { "type": "authorization", "detail": "需登录 + 订单写权限", "scope": "OC", "implementation": "网关鉴权 + 方法级权限" }
  ],
  "reuseSuggestions": [
    { "id": "RU-1", "sourceMethod": "checkStock", "sourceRef": "StockServiceImpl.java#L210", "target": { "service": "inventory-service", "class": "InventoryService", "method": "checkStock(String sku, int qty)" }, "matchType": "semantic", "similarity": 0.93, "evidence": "方法名+入参高度一致；业务均为库存充足校验", "action": "direct-reuse" }
  ],
  "testPoints": [
    { "id": "TP-1", "scenario": "正常下单主流程", "precondition": "商品有库存，用户已登录", "input": { "sku": "A001", "qty": 2 }, "steps": ["创建订单", "扣减库存"], "expected": "订单创建成功，库存扣减 2", "dbAssertions": [ { "table": "t_order", "condition": "status = CREATED" }, { "table": "t_inventory", "condition": "stock 减少 2" } ] },
    { "id": "TP-2", "scenario": "库存不足", "input": { "sku": "A001", "qty": 99999 }, "expected": "下单失败，提示库存不足", "dbAssertions": [ { "table": "t_order", "condition": "无新记录" } ] }
  ],
  "uncertainties": [
    { "id": "U-1", "type": "transaction", "location": "StockServiceImpl.java#L210", "description": "扣库存与下单的事务一致性方案需确认（本地事务 vs 最终一致）", "suggestedResolution": "扣库存走 inventory-service RPC，订单侧记状态，最终一致" }
  ]
}
```
