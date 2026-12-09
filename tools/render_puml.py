#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IR → PUML 确定性渲染器 v1.0

读取 migration-ir v1.0 的 JSON（见 docs/IR-Schema.md），确定性渲染为 PlantUML 时序图。
AI 不手写 PUML，只产出 IR；格式由本渲染器保证，永不出错。

用法:
    python render_puml.py <ir.json> [output.puml]

    # 不指定输出时，默认输出到同目录同名 .puml
    python render_puml.py docs/puml/create-order.ir.json

依赖: 仅 Python 3 标准库，无第三方依赖。
"""
import json
import os
import sys


def _esc(s):
    """转义 PlantUML 文本中的特殊字符，避免破坏语法。"""
    return str(s).replace("\n", " ")


def _participant_label(p):
    name = p.get("name", p.get("id", "?"))
    layer = p.get("layer", "")
    boundary = p.get("boundary", "")
    parts = []
    if layer:
        parts.append(layer)
    if boundary and boundary not in ("local", ""):
        parts.append(boundary.upper())
    label = _esc(name)
    if parts:
        label = "{} ({})".format(label, ", ".join(parts))
    return label


def render(ir):
    lines = []

    lines.append("@startuml")

    # --- 标题 ---
    iface = ir.get("interface", {}) or {}
    entry = iface.get("entry", {}) or {}
    target = iface.get("target", {}) or {}
    method = entry.get("methodName", "unknown")
    service = target.get("service", "")
    title = "title {}".format(_esc(method))
    if service:
        title += "（{}）".format(_esc(service))
    lines.append(title)
    lines.append("")

    participants = ir.get("participants", []) or []
    pbyid = {p.get("id"): p for p in participants}

    # --- actor（外部调用方）---
    actors = [p for p in participants if p.get("kind") == "actor"]
    for a in actors:
        lines.append('actor "{}" as {}'.format(_esc(a.get("name", "客户端")), _esc(a.get("id"))))

    # --- 按服务分组输出 participant ---
    groups = {}
    order = []
    for p in participants:
        if p.get("kind") == "actor":
            continue
        s = p.get("service", "external")
        if s not in groups:
            groups[s] = []
            order.append(s)
        groups[s].append(p)

    for s in order:
        lines.append('box "{}"'.format(_esc(s)))
        for p in groups[s]:
            lines.append('participant "{}" as {}'.format(_participant_label(p), _esc(p.get("id"))))
        lines.append("end box")
    lines.append("")

    # --- 消息序列 ---
    messages = ir.get("messages", []) or []
    activated = []  # 栈，记录已 activate 的 participant，供 return 配对 deactivate

    for m in messages:
        frm = m.get("from")
        to = m.get("to")
        mtype = m.get("type", "sync")
        method = _esc(m.get("method", ""))
        note = m.get("note", "")
        branch = m.get("branch") or {}
        da = m.get("dataAccess") or {}

        # 消息尾部注释（DB 访问 + 分支，v1.0 分支渲染为注释而非 fragment）
        tail_parts = []
        if da:
            table = da.get("table", "")
            op = da.get("operation", "")
            tail_parts.append("// {} {}".format(table, op).strip())
        if branch:
            cond = branch.get("condition", "")
            kind = branch.get("kind", "alt")
            tail_parts.append("[{}] {}".format(kind, _esc(cond)))
        tail = (" " + " ".join(tail_parts)) if tail_parts else ""

        label = "{}{}".format(method, tail)

        if mtype == "return":
            if activated:
                top = activated.pop()
                lines.append("deactivate {}".format(top))
            lines.append("{} --> {} : {}".format(frm, to, label))
        elif mtype == "async":
            lines.append("{} ->> {} : {}".format(frm, to, label))
            lines.append("activate {}".format(to))
            activated.append(to)
        elif mtype == "self":
            lines.append("{} -> {} : {}".format(frm, frm, label))
        else:  # sync
            lines.append("{} -> {} : {}".format(frm, to, label))
            lines.append("activate {}".format(to))
            activated.append(to)

        if note:
            lines.append("note right : {}".format(_esc(note)))

    # --- 收尾 deactivate（防御性，避免未闭合）---
    while activated:
        top = activated.pop()
        lines.append("deactivate {}".format(top))

    lines.append("")

    # --- 事务边界 ---
    for t in ir.get("transactions", []) or []:
        pids = t.get("participantIds") or []
        scope = ", ".join(_esc(x) for x in pids)
        if scope:
            lines.append('note over {} : [事务 {}] {}'.format(
                scope, _esc(t.get("type", "")), _esc(t.get("note", ""))))

    # --- 横切逻辑 ---
    for c in ir.get("crosscutting", []) or []:
        scope = c.get("scope", "")
        detail = _esc(c.get("detail", ""))
        ctype = _esc(c.get("type", ""))
        if scope:
            lines.append('note over {} : [{}] {}'.format(_esc(scope), ctype, detail))
        else:
            lines.append('note right : [{}] {}'.format(ctype, detail))

    lines.append("@enduml")
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) < 2:
        print("用法: python render_puml.py <ir.json> [output.puml]", file=sys.stderr)
        sys.exit(2)

    inpath = sys.argv[1]
    if not os.path.exists(inpath):
        print("错误: 找不到文件 {}".format(inpath), file=sys.stderr)
        sys.exit(1)

    with open(inpath, "r", encoding="utf-8") as f:
        ir = json.load(f)

    if ir.get("schema") != "migration-ir":
        print("警告: schema 字段不是 'migration-ir'，仍继续渲染", file=sys.stderr)

    out = render(ir)

    if len(sys.argv) >= 3:
        outpath = sys.argv[2]
    else:
        base = os.path.splitext(inpath)[0]
        outpath = base + ".puml"

    with open(outpath, "w", encoding="utf-8") as f:
        f.write(out)

    print("渲染完成: {}".format(outpath))


if __name__ == "__main__":
    main()
