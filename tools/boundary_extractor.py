#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
服务边界库反向提取器 v1.0

从已迁移的微服务代码中，自动反向提取「服务 → 数据表 / 领域词 / 包前缀」，
生成 .qoder/rules/01-service-boundary.md 的初稿，解决边界库冷启动问题。

能自动提取:
  - 数据表：@Table / @TableName 注解
  - 领域词：类名/方法名驼峰拆词 + 词频统计（英文）
  - 服务自身包前缀：package 声明

不能自动提取（需人工补）:
  - 单体侧包前缀（com.legacy.xxx → 服务）——来自已迁移映射，需单独提供
  - 中文职责描述

用法:
    python boundary_extractor.py --services <services_root> [--legacy-map <map.json>] [--output boundary.md]

参数:
    --services     已迁移服务根目录（每个服务一个子目录）
    --legacy-map   可选 JSON：{ "order-service": ["com.legacy.order", ...] }，补充单体包前缀
    --top-words    每个服务取 top N 领域词，默认 20
    --output       输出 markdown 路径，默认 01-service-boundary.md

依赖: 仅 Python 3 标准库。
"""
import argparse
import json
import os
import re
from collections import Counter

# 技术词/Java 关键词/常见前后缀，剔除后剩下的才是领域词
STOPWORDS = set("""
service services controller controllers impl repository repositories mapper mappers
dto vo do bo po dao entity entities domain app application facade facades acl
config configuration util utils helper helpers manager managers handler handlers
listener listeners exception exceptions enum request response result model
command cmd commands query queries executor exe convert converter converter
build builder parse parser factory factories context holder holder strategy
strategy provider client component components bean beans annotation
get set is add remove update delete create save find load query list page
process handle run execute main init start stop check validate verify convert
transform do does did public private protected static final class interface
abstract extends implements new return if else for while switch case break
void int long double float boolean string object integer list map set array
null true false this super try catch finally throw throws
id name code type status time date desc value key default enable flag
""".split())

CAMEL_RE = re.compile(r"[A-Z]+[a-z0-9]*|[a-z0-9]+|[A-Z]+(?=[A-Z]|$)")
TABLE_RE = re.compile(r'@Table\(name\s*=\s*"([^"]+)"\)')
TABLE_NAME_RE = re.compile(r'@TableName\((?:value\s*=\s*)?"([^"]+)"\)')


def split_camel(name):
    """驼峰拆词，返回小写词列表。"""
    return [w.lower() for w in CAMEL_RE.findall(name) if len(w) > 1]


def scan_java_files(root):
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            if fn.endswith(".java"):
                yield os.path.join(dirpath, fn)


def extract_service(root, top_words):
    """扫描单个服务目录，返回 (tables, words_counter, package_prefixes)。"""
    tables = set()
    words = Counter()
    packages = set()
    text_cache = {}

    for path in scan_java_files(root):
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        except OSError:
            continue
        text_cache[path] = text

        # 表名
        for m in TABLE_RE.finditer(text):
            tables.add(m.group(1))
        for m in TABLE_NAME_RE.finditer(text):
            tables.add(m.group(1))

        # package 前缀
        pm = re.search(r"package\s+([\w.]+)\s*;", text)
        if pm:
            pkg = pm.group(1)
            packages.add(pkg)

        # 领域词：类名 + 方法名
        cm = re.search(r"(?:public\s+)?(?:final\s+|abstract\s+)?class\s+(\w+)", text)
        if cm:
            for w in split_camel(cm.group(1)):
                words[w] += 1
        for mm in re.finditer(r"(?:public|private|protected)\s+[\w<>\[\],\s]+\s+(\w+)\s*\(", text):
            for w in split_camel(mm.group(1)):
                words[w] += 1

    # 领域词去停用词，取 top
    domain_words = [w for w, _ in words.most_common(top_words * 3) if w not in STOPWORDS][:top_words]
    return tables, domain_words, packages


def main():
    ap = argparse.ArgumentParser(description="服务边界库反向提取器")
    ap.add_argument("--services", required=True, help="已迁移服务根目录（每个服务一个子目录）")
    ap.add_argument("--legacy-map", default=None, help="可选 JSON：服务名 -> 单体包前缀列表")
    ap.add_argument("--top-words", type=int, default=20, help="每服务 top N 领域词")
    ap.add_argument("--output", default="01-service-boundary.md", help="输出 markdown 路径")
    args = ap.parse_args()

    services_root = args.services
    if not os.path.isdir(services_root):
        print("错误: 服务目录不存在 {}".format(services_root))
        return 1

    legacy_map = {}
    if args.legacy_map and os.path.exists(args.legacy_map):
        with open(args.legacy_map, "r", encoding="utf-8") as f:
            legacy_map = json.load(f)

    # 每个子目录视为一个服务
    service_dirs = sorted(
        d for d in os.listdir(services_root)
        if os.path.isdir(os.path.join(services_root, d)) and not d.startswith(".")
    )

    rows = []
    for svc in service_dirs:
        svc_root = os.path.join(services_root, svc)
        tables, words, packages = extract_service(svc_root, args.top_words)
        legacy_pkgs = legacy_map.get(svc, [])
        rows.append({
            "service": svc,
            "words": ", ".join(words),
            "legacy": ", ".join(legacy_pkgs),
            "tables": ", ".join(sorted(tables)),
        })

    # 渲染 markdown
    lines = []
    lines.append("# 服务边界库（自动生成初稿，请人工确认并补中文职责）")
    lines.append("")
    lines.append("| 服务 | 领域词 | 包前缀（单体侧） | 数据表 | 职责 |")
    lines.append("|------|--------|-----------------|--------|------|")
    for r in rows:
        lines.append("| {} | {} | {} | {} | （待填） |".format(
            r["service"], r["words"], r["legacy"], r["tables"]))
    lines.append("")
    lines.append("> 说明：领域词/数据表由代码自动提取；单体侧包前缀来自 --legacy-map（已迁移映射）；职责请人工补一句。")
    content = "\n".join(lines) + "\n"

    with open(args.output, "w", encoding="utf-8") as f:
        f.write(content)

    print("已生成: {}".format(args.output))
    print("识别到 {} 个服务".format(len(rows)))
    for r in rows:
        print("  - {}: {} 张表, {} 个领域词".format(r["service"], len(r["tables"].split(", ")) if r["tables"] else 0, len(r["words"].split(", ")) if r["words"] else 0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
