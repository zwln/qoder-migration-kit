# 服务边界库（Service Boundary）

> ★ 这是判断"接口逻辑归属哪个服务"的核心资产，请按你们实际的 15 个服务补齐。
> 规则：**确定性匹配优先**——表名 / 包前缀 / 领域词命中即归属该服务；仅当多服务都命中或都未命中时，才需要结合调用链做判断，并给出置信度。

## 归属判断顺序

1. **数据表** 命中 → 直接归属该表所在服务（最硬约束）。
2. **包前缀** 命中 → 归属对应服务。
3. **领域词** 命中 → 倾向归属，结合调用链确认。
4. 都未命中 → 结合职责描述做判断，置信度 < 0.8 时标注"需人工确认"。

## 服务清单（示例，请替换为真实 15 个服务）

| 服务 | 领域词 | 包前缀（单体侧） | 数据表 | 职责 |
|------|--------|-----------------|--------|------|
| order-service | 订单、下单、履约、取消 | `com.legacy.order` | `t_order`, `t_order_item`, `t_order_log` | 订单创建、状态流转、取消 |
| inventory-service | 库存、扣减、锁定、释放、SKU | `com.legacy.inventory`, `com.legacy.stock` | `t_inventory`, `t_stock_lock` | 库存查询、锁定、扣减、释放 |
| product-service | 商品、SPU、类目、价格 | `com.legacy.product` | `t_product`, `t_category`, `t_price` | 商品信息、类目、定价 |
| payment-service | 支付、退款、对账 | `com.legacy.payment` | `t_payment`, `t_refund` | 支付、退款、对账 |
| user-service | 用户、会员、地址、积分 | `com.legacy.user` | `t_user`, `t_address`, `t_point` | 用户、会员、收货地址 |
| ... | ... | ... | ... | ... |

## 跨服务依赖声明

| 服务 | 依赖（可调用） |
|------|---------------|
| order-service | inventory-service, product-service, user-service, payment-service |
| ... | ... |

## 判定输出格式

每次判断服务归属时，输出：

```
建议归属：<service>
依据：表 t_order 命中 order-service；包 com.legacy.order 命中
置信度：0.95  （< 0.8 时标注：需人工确认）
```
