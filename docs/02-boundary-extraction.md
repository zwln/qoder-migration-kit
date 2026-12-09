# ② 服务边界库自动构建（boundary_extractor.py）

> 解决边界库**冷启动**：不再靠人肉从零手填 15 个服务，而是从已迁移代码**反向提取**边界，生成 `01-service-boundary.md` 初稿。
> 脚本：`qoder-migration-kit/tools/boundary_extractor.py`（仅 Python 3 标准库）。

---

## 1. 为什么边界库难

边界库（服务 → 表/包/领域词/职责）是"接口归属哪个服务"的决定性资产，但它有两个冷启动难题：

1. **从零手填慢**：15 个服务，每个要理清表、包、领域词、职责。
2. **边界会漂移**：迁移推进中边界不断明确，需要持续维护。

解法：**先自动提取初稿，再人工确认 + 增量维护**，把"从零写"变成"改一改"。

---

## 2. 三类信号来源（按可信度排序）

| 优先级 | 信号来源 | 提取内容 | 可信度 |
|--------|---------|---------|--------|
| ① 最高 | **已迁移接口的映射**（单体类/包 → 服务） | 单体包前缀 → 服务 | 最高（人工确认过的事实） |
| ② 次高 | **新服务代码**（@Table、类名、包名） | 数据表、领域词、服务包前缀 | 高（自动提取） |
| ③ 辅助 | **单体代码聚类**（包结构、表结构） | 候选边界 | 中（需结合 ①② 校验） |

`boundary_extractor.py` 覆盖 ①②：① 通过 `--legacy-map` 传入，② 通过扫描服务代码自动提取。

---

## 3. 用法

```bash
# 基础用法：扫描服务代码，提取表 + 领域词
python tools/boundary_extractor.py --services <已迁移服务根目录> --output 01-service-boundary.md

# 完整用法：附加单体包映射
python tools/boundary_extractor.py \
    --services <已迁移服务根目录> \
    --legacy-map legacy-map.json \
    --output 01-service-boundary.md
```

- `--services`：已迁移服务根目录，每个服务一个子目录（如 `order-service/`、`inventory-service/`）。
- `--legacy-map`：JSON，服务名 → 单体包前缀列表（见第 4 节）。
- `--top-words`：每服务取前 N 个领域词，默认 20。

---

## 4. legacy-map.json（单体包映射）

> 模板文件已提供：项目根目录 `legacy-map.json`（复制后按真实映射替换）。

这是边界库里最关键的「单体侧包前缀」列，**只能来自已迁移事实**，脚本无法从新服务代码推断。

```json
{
  "order-service": ["com.legacy.order", "com.legacy.ordercenter"],
  "inventory-service": ["com.legacy.inventory", "com.legacy.stock"],
  "payment-service": ["com.legacy.payment"]
}
```

**这份映射怎么来**：
1. 从你们已迁移的 50 个接口里，整理「单体入口类所在包 → 迁移到的服务」。
2. 或从 `04-golden-sample.md` 里每个样例的 `monolithClass` 归纳。
3. 包前缀用**最前几段**（如 `com.legacy.order`），不要精确到子包，否则匹配范围太窄。

---

## 5. 完整流程

```mermaid
flowchart LR
    A["已迁移服务代码"] --> B["boundary_extractor.py<br/>提取表+领域词"]
    C["已迁移接口映射<br/>legacy-map.json"] --> B
    B --> D["生成 01-service-boundary.md 初稿"]
    D --> E["人工确认：补中文职责<br/>校正领域词/包前缀"]
    E --> F["随迁移推进<br/>持续增量更新"]
    F -. "新接口评审通过后<br/>更新映射" .-> C
```

1. 跑脚本生成初稿。
2. 人工补「职责」一列（一句话），校正明显的领域词噪声（如把 `order` 保留、把无意义的缩写删掉）。
3. 每次有接口评审通过，就把它的「单体包 → 服务」补进 `legacy-map.json`，重新跑脚本，边界库自动更新。

---

## 6. 已知限制

1. **只提取英文领域词**：代码里的类名/方法名是英文，中文职责（订单/库存）需人工补。
2. **表名只识别注解**：`@Table`/`@TableName` 能覆盖 JPA 与 MyBatis-Plus；手写 SQL 里的表名暂不提取（可后续加正则或接 SQL 解析）。
3. **不提取单体代码聚类**（信号 ③）：单体侧候选边界建议后续单独做，或依赖已迁移映射逐步覆盖。

---

## 7. 与 Qoder 集成

- 边界库生成后，替换/合并到 `.qoder/rules/01-service-boundary.md`。
- 建议把 `legacy-map.json` 也提交到仓库，作为边界库的"可复算源数据"。
- 后续可把本脚本封装为 MCP 工具或 hook，在每次 `/migrate:analyze` 前自动刷新边界库。
