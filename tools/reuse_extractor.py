#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
复用方法提取与匹配 v1.0

从已迁移服务代码提取公开方法签名，建立复用方法索引；支持对单体方法签名做相似度匹配，
输出可复用建议（结构化匹配，纯标准库，零依赖）。

用法:
    # 1. 建立索引
    python reuse_extractor.py --services <已迁移服务根目录> --output reuse-index.json

    # 2. 查询匹配
    python reuse_extractor.py --index reuse-index.json --query "checkStock(String sku, int qty)" --top 5

依赖: 仅 Python 3 标准库。
"""
import argparse
import json
import os
import re
import sys
from difflib import SequenceMatcher

METHOD_RE = re.compile(r'public\s+(?:static\s+)?([A-Za-z_][\w<>\[\].,\s?]*?)\s+(\w+)\s*\(([^)]*)\)')
CLASS_RE = re.compile(r'(?:public\s+)?(?:final\s+|abstract\s+)?(?:class|interface)\s+(\w+)')


def extract_param_types(params_str):
    """从参数字符串提取参数类型列表。"""
    types = []
    for part in params_str.split(","):
        part = part.strip()
        if not part:
            continue
        for tok in part.split():
            tok = tok.strip()
            if tok.startswith("@") or tok in ("final",):
                continue
            if tok:
                types.append(tok)
                break
    return types


def extract_methods(text):
    """从单个 .java 文件内容提取公开方法签名。"""
    methods = []
    for m in METHOD_RE.finditer(text):
        ret = m.group(1).strip()
        name = m.group(2)
        # 排除构造方法（方法名与类名相同）
        params = extract_param_types(m.group(3))
        methods.append({"name": name, "return": ret, "params": params})
    return methods


def name_similarity(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def params_similarity(a, b):
    if not a and not b:
        return 1.0
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def score(m1, m2):
    return 0.7 * name_similarity(m1["name"], m2["name"]) + 0.3 * params_similarity(m1["params"], m2["params"])


def action_of(s):
    if s >= 0.85:
        return "direct-reuse"
    if s >= 0.60:
        return "adapt"
    return "rewrite"


def build_index(services_root):
    index = []
    for svc in sorted(os.listdir(services_root)):
        svc_root = os.path.join(services_root, svc)
        if not os.path.isdir(svc_root) or svc.startswith("."):
            continue
        for dirpath, _d, filenames in os.walk(svc_root):
            for fn in filenames:
                if not fn.endswith(".java"):
                    continue
                path = os.path.join(dirpath, fn)
                try:
                    with open(path, "r", encoding="utf-8", errors="ignore") as f:
                        text = f.read()
                except OSError:
                    continue
                cm = CLASS_RE.search(text)
                cls = cm.group(1) if cm else os.path.splitext(fn)[0]
                for m in extract_methods(text):
                    index.append({"service": svc, "class": cls, "method": m})
    return index


def parse_query(q):
    """解析查询字符串 'name(Type a, Type b)' 为 method dict。"""
    m = re.match(r'\s*(\w+)\s*\(([^)]*)\)\s*', q)
    if not m:
        return {"name": q.strip(), "params": []}
    return {"name": m.group(1), "params": extract_param_types(m.group(2))}


def main():
    ap = argparse.ArgumentParser(description="复用方法提取与匹配")
    ap.add_argument("--services", default=None, help="已迁移服务根目录（建立索引）")
    ap.add_argument("--output", default="reuse-index.json", help="索引输出路径")
    ap.add_argument("--index", default=None, help="已存在的索引文件（查询）")
    ap.add_argument("--query", default=None, help="查询方法签名，如 'checkStock(String, int)'")
    ap.add_argument("--top", type=int, default=5, help="返回 top N")
    args = ap.parse_args()

    if args.services:
        index = build_index(args.services)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=2)
        print("索引已生成: {}（{} 个方法）".format(args.output, len(index)))
        return 0

    if args.index and args.query:
        if not os.path.exists(args.index):
            print("错误: 找不到索引文件 {}".format(args.index), file=sys.stderr)
            return 2
        with open(args.index, "r", encoding="utf-8") as f:
            index = json.load(f)
        q = parse_query(args.query)
        results = []
        for item in index:
            s = score(q, item["method"])
            results.append((s, item))
        results.sort(key=lambda x: -x[0])
        print("查询: {}".format(args.query))
        for s, item in results[:args.top]:
            m = item["method"]
            sig = "{}({})".format(m["name"], ", ".join(m["params"]) if m["params"] else "")
            print("  {:.2f}  {}  {}#{}  [{}]".format(
                s, action_of(s), item["service"], item["class"], sig))
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
