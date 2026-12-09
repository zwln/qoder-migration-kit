# ④ 复用方法库自动构建

> 解决难点 3：识别已迁移接口中可复用的方法，避免重复造轮子。
> 配套脚本：`tools/reuse_extractor.py`（结构化匹配，纯标准库）。

---

## 1. 目标

单体里很多"业务能力"在已迁移的 15 个服务里其实已经实现过了。本方案在生成时序图时，自动给出「可复用建议」，让编码阶段直接引用，而不是重新实现。

---

## 2. 双路匹配

| 方式 | 原理 | 依赖 | 落地状态 |
|------|------|------|---------|
| **结构化匹配** | 方法签名相似度（方法名 + 参数类型 + 返回类型） | 纯标准库 | ✅ `reuse_extractor.py` |
| **语义匹配** | 业务语义向量相似度（embedding） | embedding 模型 + 向量库 | 📋 方案见第 4 节 |

- **结构化匹配**先行：同名/近名 + 同参 → 快速命中，零依赖。
- **语义匹配**兜底：命名不同但业务相同（如 `checkStock` vs `isEnough`）→ 靠向量命中。

---

## 3. 结构化匹配（reuse_extractor.py）

### 3.1 流程

```
扫描已迁移服务代码 → 提取公开方法签名 → 建方法索引
                                                ↓
给定单体方法签名 → 计算相似度 → 排序 → 输出复用建议
```

### 3.2 相似度计算

- **方法名相似度**：编辑距离 / 最长公共子序列归一化。
- **参数类型相似度**：参数类型集合的 Jaccard 系数。
- **综合分** = `0.7 × 方法名相似度 + 0.3 × 参数相似度`。

### 3.3 判定阈值

| 综合分 | 建议动作（IR `reuseSuggestions.action`） |
|--------|------------------------------------------|
| ≥ 0.85 | `direct-reuse`（直接复用） |
| 0.60 ~ 0.85 | `adapt`（适配后复用） |
| < 0.60 | `rewrite`（重新实现）或不上报 |

### 3.4 用法

```bash
# 提取已迁移服务的方法签名，建立索引
python tools/reuse_extractor.py --services <已迁移服务根目录> --output reuse-index.json

# 查询单个单体方法是否有可复用实现
python tools/reuse_extractor.py --index reuse-index.json --query "checkStock(String sku, int qty)"
```

---

## 4. 语义匹配（方案，需 embedding）

结构化匹配覆盖不了"命名不同但业务相同"的情况，语义匹配补上：

### 4.1 模型选型

| 选项 | 优点 | 缺点 |
|------|------|------|
| 本地小模型（如 bge-small、all-MiniLM） | 免费、离线、可控 | 需部署、精度略低 |
| 云 API（如通义/OpenAI embedding） | 精度高、免部署 | 有成本、依赖网络 |

> 建议先用云 API 快速验证价值，规模上来后再换本地模型。

### 4.2 向量库选型

| 选项 | 适用 |
|------|------|
| pgvector | 已有 PostgreSQL 时最省事 |
| FAISS | 本地、轻量、无服务依赖 |
| Milvus | 大规模、生产级 |

> 15 个服务、方法量级几千~几万，**FAISS 或 pgvector 足够**。

### 4.3 检索流程

```
已迁移方法 → embedding → 存向量库
单体方法 → embedding → top-K 检索 → 阈值过滤 → 输出复用建议
```

### 4.4 落地形态

封装为 **Qoder MCP 工具**（`reuse_search`），让 `/migrate:analyze` 在分析时自动调用，而非手动跑脚本。

---

## 5. 数据来源

| 来源 | 内容 | 自动性 |
|------|------|--------|
| 已迁移服务代码 | 公开方法签名（结构化） | ✅ 自动 |
| 已迁移接口的 IR `reuseSuggestions` | 人工确认过的复用关系 | ✅ 随迁移积累 |
| 单体方法 | 待匹配的查询 | 半自动 |

---

## 6. 与 IR 的对应

复用建议写入 IR 的 `reuseSuggestions` 数组：

```json
{
  "id": "RU-1",
  "sourceMethod": "checkStock",
  "target": { "service": "inventory-service", "class": "InventoryService", "method": "checkStock(String, int)" },
  "matchType": "signature",
  "similarity": 0.93,
  "action": "direct-reuse"
}
```

`matchType`：`signature`（结构化命中）或 `semantic`（语义命中）。
