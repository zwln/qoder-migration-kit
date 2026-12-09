#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IR 校验器 v1.0

校验 migration-ir v1.0 的 JSON 是否符合 docs/IR-Schema.md 第 5 节的约束规则。
与 render_puml.py 配对：先校验、再渲染，把"架构规范强制"落成可执行代码。

用法:
    python validate_ir.py <ir.json>

    # 可选：传入服务边界数据，启用规则 8/9（服务归属、DB 归属）
    python validate_ir.py <ir.json> --boundary boundary.json

    # 失败即返回非零退出码
    python validate_ir.py <ir.json> --strict

退出码:
    0 = 通过（无 error）
    1 = 存在 error（--strict 时 warning 也计为失败）
    2 = 用法错误 / 文件不存在

依赖: 仅 Python 3 标准库。
"""
import argparse
import json
import os
import sys
from collections import Counter

# 同服务内合法的分层跳转 (from.layer -> to.layer)
VALID_LOCAL_TRANSITIONS = {
    ("adapter", "app"),
    ("app", "domain"),
    ("app", "infrastructure"),
    ("domain", "domain"),
    ("domain", "infrastructure"),
    ("infrastructure", "infrastructure"),
}


def _check_unique(items, field, label, errors):
    vals = [x.get(field) for x in items if isinstance(x, dict)]
    dup = [v for v, c in Counter(vals).items() if c > 1 and v is not None]
    if dup:
        errors.append("[规则3] {} 的 {} 存在重复: {}".format(label, field, dup))


def validate(ir, boundary=None):
    errors = []
    warnings = []

    participants = ir.get("participants", []) or []
    messages = ir.get("messages", []) or []
    transactions = ir.get("transactions", []) or []
    crosscutting = ir.get("crosscutting", []) or []
    uncertainties = ir.get("uncertainties", []) or []
    reuse = ir.get("reuseSuggestions", []) or []
    testpoints = ir.get("testPoints", []) or []

    pid_set = {p.get("id") for p in participants}
    pbyid = {p.get("id"): p for p in participants}
    tid_set = {t.get("id") for t in transactions}

    # 规则3: 唯一性
    _check_unique(participants, "id", "participants", errors)
    _check_unique(transactions, "id", "transactions", errors)
    _check_unique(reuse, "id", "reuseSuggestions", errors)
    _check_unique(testpoints, "id", "testPoints", errors)
    _check_unique(uncertainties, "id", "uncertainties", errors)

    # 规则1/2: 引用完整性
    for m in messages:
        seq = m.get("seq")
        if m.get("from") not in pid_set:
            errors.append("[规则1] message seq={} 的 from={} 不在 participants.id 中".format(seq, m.get("from")))
        if m.get("to") not in pid_set:
            errors.append("[规则1] message seq={} 的 to={} 不在 participants.id 中".format(seq, m.get("to")))
        da = m.get("dataAccess") or {}
        if da.get("transaction") and da["transaction"] not in tid_set:
            errors.append("[规则2] message seq={} 的 dataAccess.transaction={} 不在 transactions.id 中".format(seq, da["transaction"]))

    # 规则4: 序号连续
    seqs = [m.get("seq") for m in messages]
    if seqs:
        expected = list(range(1, len(seqs) + 1))
        if seqs != expected:
            errors.append("[规则4] messages.seq 应为 1..N 连续，期望 {}，实际 {}".format(expected, seqs))

    # 规则5: 低置信度需有待确认项
    iface = ir.get("interface", {}) or {}
    conf = iface.get("confidence")
    if conf is not None and conf < 0.8 and not uncertainties:
        warnings.append("[规则5] interface.confidence={} < 0.8，但 uncertainties 为空，建议补充待人工确认项".format(conf))

    # 规则6/7: 分层依赖方向 + 跨服务边界（仅检查真正的调用，return/self 跳过）
    for m in messages:
        if m.get("type") in ("return", "self"):
            continue
        f = pbyid.get(m.get("from"))
        t = pbyid.get(m.get("to"))
        if not f or not t:
            continue
        if f.get("kind") == "actor" or t.get("kind") == "actor":
            continue
        f_svc, t_svc = f.get("service"), t.get("service")
        f_layer, t_layer = f.get("layer"), t.get("layer")
        if "external" in (f_layer, t_layer):
            continue
        seq = m.get("seq")
        if f_svc == t_svc:
            if (f_layer, t_layer) not in VALID_LOCAL_TRANSITIONS:
                errors.append("[规则6] message seq={} 同服务内非法分层跳转: {}({}) -> {}({})".format(
                    seq, f.get("name"), f_layer, t.get("name"), t_layer))
        else:
            if t_layer != "adapter":
                errors.append("[规则7] message seq={} 跨服务调用目标必须为 adapter 层，实际 {}({}) 是 {}".format(
                    seq, t.get("name"), t_svc, t_layer))
            msg_boundary = m.get("boundary") or t.get("boundary")
            if msg_boundary not in ("rpc", "mq"):
                warnings.append("[规则7] message seq={} 跨服务调用 boundary 建议为 rpc/mq，实际 {}".format(seq, msg_boundary))

    # 规则8/9: 服务归属 / DB 归属（需 --boundary）
    if boundary:
        services = set(boundary.get("services", []) or [])
        tables = boundary.get("tables", {}) or {}
        for p in participants:
            if p.get("service") and p["service"] != "external" and p["service"] not in services:
                errors.append("[规则8] participant {}({}) 的服务 {} 不在服务边界库中".format(
                    p.get("id"), p.get("name"), p["service"]))
        for m in messages:
            da = m.get("dataAccess") or {}
            table = da.get("table")
            if not table or table not in tables:
                continue
            f = pbyid.get(m.get("from"))
            owner = tables[table]
            if f and f.get("service") != owner:
                # 归属不一致，若未在 uncertainties 中说明则告警
                warnings.append("[规则9] message seq={} 访问表 {} 归属 {}，但调用方 {} 属于 {}（若已人工确认可忽略）".format(
                    m.get("seq"), table, owner, f.get("name"), f.get("service")))

    # 规则10: 孤儿事务
    referenced_tx = set()
    for m in messages:
        da = m.get("dataAccess") or {}
        if da.get("transaction"):
            referenced_tx.add(da["transaction"])
    for t in transactions:
        if t.get("id") not in referenced_tx:
            warnings.append("[规则10] transaction {} 未被任何 dataAccess 引用".format(t.get("id")))

    # 规则11: crosscutting scope 应指向 participant.id 或 message.seq
    seq_set = {str(m.get("seq")) for m in messages}
    for c in crosscutting:
        scope = c.get("scope")
        if scope and scope not in pid_set and str(scope) not in seq_set:
            warnings.append("[规则11] crosscutting scope={} 既不是 participant.id 也不是 message.seq".format(scope))

    return errors, warnings


def main():
    ap = argparse.ArgumentParser(description="IR 校验器")
    ap.add_argument("ir", help="migration-ir JSON 文件路径")
    ap.add_argument("--boundary", default=None, help="可选：服务边界数据 JSON，启用规则 8/9")
    ap.add_argument("--strict", action="store_true", help="warning 也计为失败")
    args = ap.parse_args()

    if not os.path.exists(args.ir):
        print("错误: 找不到文件 {}".format(args.ir), file=sys.stderr)
        return 2

    with open(args.ir, "r", encoding="utf-8") as f:
        ir = json.load(f)

    boundary = None
    if args.boundary:
        if not os.path.exists(args.boundary):
            print("错误: 找不到 boundary 文件 {}".format(args.boundary), file=sys.stderr)
            return 2
        with open(args.boundary, "r", encoding="utf-8") as f:
            boundary = json.load(f)

    errors, warnings = validate(ir, boundary)

    print("=== IR 校验结果 ===")
    print("error: {} 条".format(len(errors)))
    print("warning: {} 条".format(len(warnings)))
    for e in errors:
        print("  [ERROR] " + e)
    for w in warnings:
        print("  [WARN ] " + w)

    if errors:
        print("结论: 不通过（存在 error）")
        return 1
    if args.strict and warnings:
        print("结论: 不通过（--strict，存在 warning）")
        return 1
    print("结论: 通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
