# ③ 调用链切片（callgraph.py）

> 解决"大单体仓库无法全文喂给 LLM"的问题：先做**调用链切片**，只把相关代码喂给 AI。
> 脚本：`qoder-migration-kit/tools/callgraph.py`（仅 Python 3 标准库）。

---

## 1. 为什么需要切片

上下文是 AI 生成质量的**物理上限**：

| 做法 | 问题 |
|------|------|
| 全文喂整个仓库 | token 爆炸，成本高，且噪声淹没重点 |
| 只读入口方法 | 逻辑读不全，调用链遗漏，时序图画错 |
| **先切片，再按切片读** | 只读相关调用链，范围准、成本低、不易漏 |

---

## 2. 切片策略（5 条）

### 2.1 深度控制
- 默认从入口方法向下追踪 **3 层**（入口 → 服务 → 领域/仓储/跨服务）。
- 深度达到上限时标记 `...截断`，提示 AI 该分支需人工深挖。

### 2.2 剪枝规则（跳过无意义调用）
- **getter/setter**、`toString`、`equals`、`hashCode`。
- **日志**（`log.info/debug/error`）、**DTO 转换**（`BeanUtils.copyProperties`、`Converter`）。
- **纯工具类**（`StringUtils`、`CollectionUtils`、`Objects` 等第三方）。

### 2.3 白名单/黑名单（包级）
- 只追踪**业务包**（如 `com.legacy.*`），跳过 `java.*`、`javax.*`、`org.springframework.*`、`com.alibaba.*` 等框架/三方包。
- 调用图解析到三方类时标记 `未解析(外部/第三方)`，不继续下钻。

### 2.4 跨模块定位
- 单体若是 Maven 多模块，用**简单类名 + 包名**定位目标类；同名类取全限定匹配，退化取第一个并标注。

### 2.5 显式标记横切与 DB
- 解析每个方法体时，标注 `DB:<表名>` 和 `TX:@Transactional` 等，让时序图的 DB 访问/事务边界有据可依。

---

## 3. 用法

```bash
# 打印调用链
python tools/callgraph.py --root <单体项目根> --entry com.legacy.order.OrderController.createOrder --depth 3

# 输出到文件
python tools/callgraph.py --root <单体项目根> --entry com.legacy.order.OrderController.createOrder --depth 3 --output callgraph.md
```

输出示例：

```
# 调用链：com.legacy.order.OrderController.createOrder
[L0] OrderController.createOrder
  [L1] OrderServiceImpl.createOrder | TX:@Transactional
    [L2] OrderDomainService.validateAndCreate
      [L3] OrderRepository.save | DB:t_order
    [L2] StockService.checkStock | 未解析(外部/第三方)
```

---

## 4. 与 AI 的配合（关键）

`/migrate:analyze` 的正确姿势是**先切片、再读代码**：

```
① 跑 callgraph.py 得到调用链清单（缩小范围 + 提供线索）
② AI 按清单逐条 Read 相关类的相关方法（只读切片命中的代码）
③ AI 输出分析报告（服务归属 / 复用 / 事务 / 横切）
```

这样 AI 不是"凭感觉读代码"，而是"按切片清单定向读取"，既省 token 又不易漏。

---

## 5. 已知限制（诚实声明）

| 场景 | 影响 | 兜底 |
|------|------|------|
| 反射 / 动态代理 | 调用目标解析不到 | 标记 `未解析`，AI 结合配置类人工确认 |
| 接口多态 | 接口方法调不到具体实现 | 标记 `未解析(接口/继承)`，AI 找实现类 |
| 泛型 / Lambda | 方法体匹配可能偏差 | 粗匹配仍能给出大部分调用，AI 补充 |
| 手写 SQL | 表名正则可能漏 | 补充正则或接 SQL 解析（后续） |

> 定位：本工具是**启发式切片器**，用来"缩小范围 + 提供线索"，不是精确调用图。精确调用图建议后续引入 JavaParser/Spoon，本脚本作为零依赖的快速起步版。

---

## 6. 进阶路线

1. **Phase 1（当前）**：正则启发式切片，零依赖，快速可用。
2. **Phase 2**：引入 JavaParser 做精确 AST 调用图，处理接口多态、泛型。
3. **Phase 3**：封装为 Qoder MCP 工具，让 `/migrate:analyze` 自动调用，无需手动跑脚本。
