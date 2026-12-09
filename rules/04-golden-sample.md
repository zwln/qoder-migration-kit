# 黄金样例（Few-shot 参考）

> 以下是一个评审通过的标准样例：单体接口 → 决策 → IR → PUML。
> 生成新接口的时序图时，严格参照此格式与粒度。
> 每评审通过一个接口，就追加一个样例到这里。

---

## 样例：createOrder（下单接口）

**单体入口**：`com.legacy.order.OrderController#createOrder(CreateOrderCmd)`

**决策**：
- 建议归属：`order-service`（表 `t_order` 命中；包 `com.legacy.order` 命中），置信度 0.95
- 跨服务：扣库存 → `inventory-service`（RPC，最终一致）
- 复用建议：`checkStock` → `inventory-service#InventoryService.checkStock`，相似度 0.93
- 横切：入口 `@Transactional`、幂等键 `orderNo`、需登录 + 订单写权限

**IR（精简）**（完整字段定义与约束见 `docs/IR-Schema.md`）：

```json
{
  "interface": {
    "monolithMethod": "createOrder",
    "entryService": "order-service",
    "entryLayer": "adapter",
    "confidence": 0.95
  },
  "participants": [
    {"id":"OC","name":"OrderController","service":"order-service","layer":"adapter","ref":"OrderController.java#L120"},
    {"id":"OA","name":"OrderAppService","service":"order-service","layer":"app","ref":"OrderServiceImpl.java#L88"},
    {"id":"OD","name":"OrderDomainService","service":"order-service","layer":"domain"},
    {"id":"OR","name":"OrderRepository","service":"order-service","layer":"infrastructure"},
    {"id":"IF","name":"InventoryFacade","service":"inventory-service","layer":"adapter","boundary":"RPC"}
  ],
  "messages": [
    {"seq":1,"from":"OC","to":"OA","method":"createOrder(CreateOrderCmd)"},
    {"seq":2,"from":"OA","to":"OD","method":"validateAndCreate()"},
    {"seq":3,"from":"OD","to":"OR","method":"save(Order)","db":{"table":"t_order","boundary":"本服务事务内"}},
    {"seq":4,"from":"OA","to":"IF","method":"deductStock(sku,qty)","boundary":"RPC","tx":"最终一致"}
  ],
  "crosscutting": [
    {"type":"transaction","detail":"入口 @Transactional，含跨服务RPC需降级为最终一致"},
    {"type":"idempotent","detail":"幂等键 orderNo"}
  ]
}
```

**PUML**：

```plantuml
@startuml
title createOrder 下单流程（order-service）
actor 客户端 as Client
box "order-service"
participant "OrderController (adapter)" as OC
participant "OrderAppService (app)" as OA
participant "OrderDomainService (domain)" as OD
participant "OrderRepository (infrastructure)" as OR
end box
box "inventory-service"
participant "InventoryFacade (adapter, RPC)" as IF
end box

Client -> OC : createOrder(CreateOrderCmd)
OC -> OA : createOrder(CreateOrderCmd)
activate OA
OA -> OD : validateAndCreate()
activate OD
OD -> OR : save(Order)  // t_order 本服务事务内
activate OR
OR --> OD : orderId
deactivate OR
OD --> OA : order
deactivate OD
OA -> IF : deductStock(sku, qty)  // 跨服务 RPC，最终一致
activate IF
IF --> OA : ok
deactivate IF
OA --> OC : orderId
deactivate OA
OC --> Client : 200 orderId

note over OA : 入口 @Transactional，跨服务RPC需降级为最终一致
note over OA : 幂等键 orderNo
@enduml
```
