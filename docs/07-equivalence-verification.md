# ⑦ 语义等价验证

> 解决难点 6：证明迁移后的新服务逻辑与单体老接口**行为等价**，而不是"看起来对"。
> 配套脚本：`tools/equivalence_check.py`（新旧快照 diff，纯标准库）。

---

## 1. 目标

时序图只能描述"要做什么"，不能证明"没迁错"。语义等价验证把"迁移正确性"变成可执行、可量化的检查。

---

## 2. 三层验证

| 层 | 手段 | 验证什么 |
|----|------|---------|
| ① 接口回放对比 | 同一输入喂老接口和新接口，对比输出 | 返回结果、错误码、副作用 |
| ② DB 快照 diff | 执行前后对库做快照，diff 差异 | 数据落库是否正确 |
| ③ 行为等价断言 | 关键分支/边界/异常逐条断言 | 分支覆盖与异常路径 |

---

## 3. 测试要点 → 用例

IR 的 `testPoints` 数组（生成时序图时同步产出）就是验证用例的来源：

```json
{
  "id": "TP-1",
  "scenario": "正常下单主流程",
  "input": { "sku": "A001", "qty": 2 },
  "expected": "订单创建成功，库存扣减 2",
  "dbAssertions": [
    { "table": "t_order", "condition": "status = CREATED" },
    { "table": "t_inventory", "condition": "stock 减少 2" }
  ]
}
```

迁移编码完成后，对每个 `testPoint` 执行：
1. 构造 `input`，分别调老接口、新接口。
2. 对比返回结果（第 ① 层）。
3. 对比 `dbAssertions`（第 ② 层）。

---

## 4. 轻量对比工具（equivalence_check.py）

真正跑接口需要老/新系统都部署，工具无法替代部署；但**对比已导出的快照**这一步可以自动化：

```
输入：老接口快照 old.json + 新接口快照 new.json
输出：结构化差异清单
```

快照格式约定：

```json
{
  "output": { "code": 200, "body": { "orderId": "O123" } },
  "dbSnapshot": {
    "t_order": [ { "id": 1, "status": "CREATED" } ],
    "t_inventory": [ { "sku": "A001", "stock": 8 } ]
  }
}
```

用法：

```bash
python tools/equivalence_check.py --old old.json --new new.json
```

输出差异时支持 `--ignore output.timestamp` 这类字段级忽略（排除时间戳等噪声字段）。

---

## 5. 集成与通过标准

| 阶段 | 动作 |
|------|------|
| 生成时序图时 | 产出 `testPoints`（验证用例） |
| 编码完成后 | 对每个 testPoint 回放老/新接口，导快照 |
| 对比 | `equivalence_check.py` diff 快照 |
| **通过标准** | 全部 testPoint 的 output 与 dbSnapshot 无差异（忽略白名单字段外） |

> 等价验证不通过，不得进入上线评审。验证通过后，该接口的 testPoints 也可沉淀为回归用例库。
