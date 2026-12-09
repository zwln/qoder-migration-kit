#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
调用链切片器 v1.0

给定单体入口（类#方法），用轻量启发式静态分析提取调用链（BFS），
输出调用链清单，供 AI 精准读取相关代码，避免把整个大仓库全文喂给 LLM。

定位：本工具是"缩小范围 + 提供线索"的启发式切片器，不是精确调用图。
反射、动态代理、接口多态、泛型擦除等场景会标记为 [未解析]，交给 AI/人工判断。

用法:
    python callgraph.py --root <monolith_root> --entry com.legacy.order.OrderController.createOrder [--depth 3]

参数:
    --root      单体项目根目录
    --entry     入口，格式 <全限定类名>.<方法名>
    --depth     最大追踪深度，默认 3
    --output    输出 markdown，默认打印到 stdout

依赖: 仅 Python 3 标准库。
"""
import argparse
import os
import re

# 控制流关键字/伪调用，裸调用匹配时排除
KEYWORDS = set("""
if else for while switch case catch return new synchronized throw assert do
instanceof try finally class interface enum record package import extends implements
void int long double float boolean byte char short null true false this super
""".split())

FIELD_RE = re.compile(r'(?:private|protected|public)\s+([A-Z]\w*(?:<[^;>]*>)?)\s+(\w+)\s*[;=]')
CLASS_RE = re.compile(r'(?:public\s+)?(?:final\s+|abstract\s+)?(?:class|interface|enum)\s+(\w+)')
METHOD_RE = re.compile(r'(?:public|private|protected)?\s*(?:static\s+)?[\w<>\[\],\s?]+\s+(\w+)\s*\([^)]*\)\s*(?:throws\s+[\w,\s]+)?\{')
DB_RE = re.compile(r'@Table\(name\s*=\s*"([^"]+)"\)|@TableName\("([^"]+)"\)|insert\s+into\s+(\w+)|update\s+(\w+)|delete\s+from\s+(\w+)|from\s+(\w+)', re.IGNORECASE)
TX_RE = re.compile(r'@Transactional|@Async|@Cacheable|@CacheEvict|@Idempotent|@PreAuthorize|@RequiresPermissions')


def find_java_files(root):
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            if fn.endswith(".java"):
                yield os.path.join(dirpath, fn)


def strip_generic(t):
    return t.split("<")[0].strip()


class Index:
    """轻量符号索引：简单类名 -> {path, package, content, fields, methods}"""

    def __init__(self, root):
        self.root = root
        self.classes = {}
        self._build()

    def _build(self):
        for path in find_java_files(self.root):
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read()
            except OSError:
                continue
            pkg_m = re.search(r"package\s+([\w.]+)\s*;", text)
            pkg = pkg_m.group(1) if pkg_m else ""
            for cm in CLASS_RE.finditer(text):
                name = cm.group(1)
                if name not in self.classes:
                    self.classes[name] = []
                self.classes[name].append({
                    "path": path,
                    "package": pkg,
                    "content": text,
                    "fields": self._parse_fields(text),
                    "methods": self._parse_methods(text),
                })

    @staticmethod
    def _parse_fields(text):
        fields = {}
        for m in FIELD_RE.finditer(text):
            ftype = strip_generic(m.group(1))
            fname = m.group(2)
            fields[fname] = ftype
        return fields

    @staticmethod
    def _parse_methods(text):
        methods = {}
        for m in METHOD_RE.finditer(text):
            methods[m.group(1)] = m.start()
        return methods

    def find_class(self, fqcn):
        """全限定名优先，退化到简单类名。返回候选列表。"""
        simple = fqcn.split(".")[-1]
        cands = self.classes.get(simple, [])
        for c in cands:
            if c["package"] == fqcn.rsplit(".", 1)[0]:
                return c
        return cands[0] if cands else None

    def resolve_type(self, simple_type):
        """类型名 -> 类记录（简单名匹配）。"""
        cands = self.classes.get(simple_type)
        return cands[0] if cands else None


def extract_calls(text, fields):
    """提取方法调用，返回 [(target_type_or_None, method, kind)]。"""
    calls = []
    # this.method(...) 或裸 method(...)
    for m in re.finditer(r'this\.(\w+)\s*\(', text):
        calls.append((None, m.group(1), "self"))
    for m in re.finditer(r'(?<![\w.])(\w+)\s*\(', text):
        name = m.group(1)
        if name in KEYWORDS or name[0].isupper():
            continue
        calls.append((None, name, "self"))
    # obj.method(...) / Class.method(...)
    for m in re.finditer(r'\b(\w+)\.(\w+)\s*\(', text):
        receiver, method = m.group(1), m.group(2)
        if receiver in fields:
            calls.append((fields[receiver], method, "field"))
        elif receiver in ("this", "super"):
            calls.append((None, method, "self"))
        else:
            calls.append((receiver, method, "static-or-unresolved"))
    return calls


def get_method_body(text, method_start):
    """从方法定义处取大括号体（粗匹配）。"""
    idx = text.find("{", method_start)
    if idx < 0:
        return ""
    depth = 0
    for i in range(idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[idx:i + 1]
    return text[idx:]


def annotate(text):
    """提取 DB 访问与横切注解标记。"""
    tags = []
    for m in DB_RE.finditer(text):
        t = next((g for g in m.groups() if g), None)
        if t:
            tags.append("DB:" + t)
    if TX_RE.search(text):
        tags.append("TX:" + TX_RE.search(text).group(0).lstrip("@"))
    return tags


def slice_callgraph(index, entry, max_depth):
    fq_class, _, method = entry.rpartition(".")
    cls = index.find_class(fq_class)
    if cls is None:
        print("错误: 找不到类 {}".format(fq_class))
        return None

    root_node = {
        "cls": fq_class.split(".")[-1],
        "pkg": cls["package"],
        "method": method,
        "path": cls["path"],
        "tags": [],
        "children": [],
    }
    # 定位入口方法体
    method_start = cls["methods"].get(method)
    if method_start is None:
        print("错误: 类 {} 中找不到方法 {}".format(root_node["cls"], method))
        return None
    body = get_method_body(cls["content"], method_start)
    root_node["tags"] = annotate(body)

    visited = set()
    queue = [(root_node, cls, 0)]

    while queue:
        node, cur_cls, depth = queue.pop(0)
        key = (cur_cls["package"], node["cls"], node["method"])
        if key in visited or depth >= max_depth:
            if depth >= max_depth:
                node["tags"].append("...截断(达最大深度)")
            continue
        visited.add(key)

        method_start = cur_cls["methods"].get(node["method"])
        if method_start is None:
            continue
        body = get_method_body(cur_cls["content"], method_start)

        for target_type, target_method, kind in extract_calls(body, cur_cls["fields"]):
            child = {
                "cls": None,
                "pkg": "",
                "method": target_method,
                "path": "",
                "kind": kind,
                "tags": [],
                "children": [],
            }
            if target_type:
                tcls = index.resolve_type(target_type)
                if tcls:
                    child["cls"] = target_type
                    child["pkg"] = tcls["package"]
                    child["path"] = tcls["path"]
                    mstart = tcls["methods"].get(target_method)
                    if mstart is not None:
                        child["tags"] = annotate(get_method_body(tcls["content"], mstart))
                    queue.append((child, tcls, depth + 1))
                else:
                    child["cls"] = target_type
                    child["tags"].append("未解析(外部/第三方)")
            else:
                # 本类调用
                child["cls"] = node["cls"]
                child["pkg"] = cur_cls["package"]
                child["path"] = cur_cls["path"]
                mstart = cur_cls["methods"].get(target_method)
                if mstart is not None:
                    child["tags"] = annotate(get_method_body(cur_cls["content"], mstart))
                    queue.append((child, cur_cls, depth + 1))
                else:
                    child["tags"].append("未解析(接口/继承)")
            node["children"].append(child)

    return root_node


def render_tree(node, depth=0):
    indent = "  " * depth
    tags = (" | " + ", ".join(node["tags"])) if node["tags"] else ""
    line = "{}[L{}] {}.{}{}".format(indent, depth, node["cls"] or "?", node["method"], tags)
    lines = [line]
    for c in node["children"]:
        lines.extend(render_tree(c, depth + 1))
    return lines


def main():
    ap = argparse.ArgumentParser(description="调用链切片器")
    ap.add_argument("--root", required=True, help="单体项目根目录")
    ap.add_argument("--entry", required=True, help="入口，如 com.legacy.order.OrderController.createOrder")
    ap.add_argument("--depth", type=int, default=3, help="最大深度")
    ap.add_argument("--output", default=None, help="输出 markdown 路径（默认打印）")
    args = ap.parse_args()

    if not os.path.isdir(args.root):
        print("错误: 目录不存在 {}".format(args.root))
        return 1

    index = Index(args.root)
    tree = slice_callgraph(index, args.entry, args.depth)
    if tree is None:
        return 1

    lines = []
    lines.append("# 调用链：{}".format(args.entry))
    lines.append("")
    lines.append("> 轻量启发式切片，深度上限 {}。标注 `未解析` 处需 AI 结合代码确认。".format(args.depth))
    lines.append("")
    lines.extend(render_tree(tree))

    content = "\n".join(lines) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(content)
        print("已生成: {}".format(args.output))
    else:
        print(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
