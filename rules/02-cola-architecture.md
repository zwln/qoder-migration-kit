# COLA 架构规范与校验清单

> 新服务采用 DDD + COLA 分层架构。生成时序图时，participant 必须携带「服务 + 分层」标签，且依赖方向必须符合本清单。

## 分层定义（COLA）

| 层 | 职责 | 典型类名后缀/前缀 |
|----|------|------------------|
| adapter（适配层） | 协议接入（REST/RPC/MQ）、DTO 转换、防腐（ACL） | `*Controller`, `*Facade`, `*Converter`, `*ACL` |
| app（应用层） | 用例编排、事务边界、跨领域/跨服务编排 | `*AppService`, `*CmdExe`, `*QueryExe` |
| domain（领域层） | 领域模型、领域服务、端口接口（不实现） | `*DomainService`, `*Entity`, `*Aggregate`, `*Gateway`(接口) |
| infrastructure（基础设施层） | 端口实现、DB/MQ/缓存、RPC 客户端 | `*Repository`, `*Impl`, `*Mapper`, `*GatewayImpl` |

## 依赖方向（硬约束，违规即不合格）

1. **domain 不依赖 infrastructure**：domain 只定义端口接口，实现放 infra。
2. **app 只依赖 domain 端口**：app 通过接口调 domain，不得直接 new 实现类。
3. **adapter 依赖 app**：adapter 只暴露 app 能力，不绕过 app 直接调 domain。
4. **跨服务调用必须落在 adapter 层**：服务 A 调服务 B，只能通过 B 的 `*Facade`/RPC 接口，不得直接调 B 的 domain。
5. **同一服务内**：调用方向 adapter → app → domain → infrastructure，不反向。

## PUML 校验清单（生成后逐条自检）

- [ ] 每个 participant 都标注了 `(服务名 + 分层)`。
- [ ] 没有 domain → infrastructure 的调用箭头。
- [ ] 没有 adapter → domain 的越层调用。
- [ ] 跨服务箭头只落在对方 adapter 层的 `*Facade`。
- [ ] 入口 @Transactional、跨服务 RPC、DB 写操作，都已用 note 标注事务边界。
- [ ] 幂等/权限/缓存/多租户等横切逻辑已用 note 标注。
- [ ] 每个关键调用有 `#行号` 源码引用。

## 命名规范（PUML participant 命名）

```
服务名：kebab-case（如 order-service、inventory-service）
participant 名称：类名 + 分层，如 "OrderAppService (app)"
跨服务 participant：类名 + (adapter, RPC)，如 "InventoryFacade (adapter, RPC)"
```
