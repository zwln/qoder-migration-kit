#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
等价性快照对比工具 v1.0

对比老接口与新接口的「输出 + DB 快照」两个 JSON，输出结构化差异清单。
用于语义等价验证（docs/07-equivalence-verification.md）的第 ①/② 层。

用法:
    python equivalence_check.py --old old.json --new new.json
    python equivalence_check.py --old old.json --new new.json --ignore output.timestamp,output.requestId

快照格式:
    {
      "output": { "code": 200, "body": { "orderId": "O123" } },
      "dbSnapshot": { "t_order": [ { "id": 1, "status": "CREATED" } ] }
    }

退出码: 0 = 无差异（等价）; 1 = 存在差异; 2 = 用法错误
依赖: 仅 Python 3 标准库。
"""
import argparse
import json
import sys


def _is_ignored(path, ignores):
    for ig in ignores:
        if path == ig or path.startswith(ig + ".") or path.startswith(ig + "["):
            return True
    return False


def diff(old, new, path="", ignores=None, diffs=None):
    if diffs is None:
        diffs = []
    if _is_ignored(path, ignores or []):
        return diffs

    if type(old) is not type(new):
        diffs.append((path, "类型不同", old, new))
    elif isinstance(old, dict):
        for k in sorted(set(old) | set(new)):
            p = "{}.{}".format(path, k) if path else k
            if k not in old:
                diffs.append((p, "仅新有", None, new[k]))
            elif k not in new:
                diffs.append((p, "仅老有", old[k], None))
            else:
                diff(old[k], new[k], p, ignores, diffs)
    elif isinstance(old, list):
        if len(old) != len(new):
            diffs.append((path, "长度不同", len(old), len(new)))
        for i in range(min(len(old), len(new))):
            diff(old[i], new[i], "{}[{}]".format(path, i), ignores, diffs)
    else:
        if old != new:
            diffs.append((path, "值不同", old, new))
    return diffs


def main():
    ap = argparse.ArgumentParser(description="等价性快照对比")
    ap.add_argument("--old", required=True, help="老接口快照 JSON")
    ap.add_argument("--new", required=True, help="新接口快照 JSON")
    ap.add_argument("--ignore", default="", help="忽略字段路径，逗号分隔，如 output.timestamp")
    args = ap.parse_args()

    for p in (args.old, args.new):
        try:
            with open(p, "r", encoding="utf-8") as f:
                json.load(f)
        except FileNotFoundError:
            print("错误: 找不到文件 {}".format(p), file=sys.stderr)
            return 2
        except json.JSONDecodeError as e:
            print("错误: JSON 解析失败 {}: {}".format(p, e), file=sys.stderr)
            return 2

    with open(args.old, "r", encoding="utf-8") as f:
        old = json.load(f)
    with open(args.new, "r", encoding="utf-8") as f:
        new = json.load(f)

    ignores = [x.strip() for x in args.ignore.split(",") if x.strip()]
    diffs = diff(old, new, ignores=ignores)

    print("=== 等价性对比结果 ===")
    print("差异: {} 处".format(len(diffs)))
    for path, kind, o, n in diffs:
        print("  [{}] {} | 老: {} | 新: {}".format(kind, path, o, n))

    if diffs:
        print("结论: 不等价（存在差异）")
        return 1
    print("结论: 等价（无差异）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
