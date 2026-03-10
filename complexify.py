#!/usr/bin/env python3
"""complexify — Python code complexity analyzer.

Zero dependencies. Computes cyclomatic complexity, cognitive complexity,
function length, and nesting depth for Python files.

Usage:
    complexify.py <path> [--threshold 10] [--json] [--sort complexity]
"""

import argparse
import ast
import json
import os
import sys
from pathlib import Path


class ComplexityVisitor(ast.NodeVisitor):
    """Compute cyclomatic + cognitive complexity for functions/methods."""

    def __init__(self):
        self.functions = []
        self._current = None

    def _analyze_function(self, node, name, filepath):
        # Cyclomatic complexity: start at 1, +1 for each decision point
        cc = 1
        # Cognitive complexity: like CC but penalizes nesting
        cognitive = 0
        max_depth = 0

        def walk(n, depth=0):
            nonlocal cc, cognitive, max_depth
            max_depth = max(max_depth, depth)

            for child in ast.iter_child_nodes(n):
                # Decision points (cyclomatic)
                if isinstance(child, (ast.If, ast.While, ast.For, ast.ExceptHandler)):
                    cc += 1
                    cognitive += 1 + depth  # nesting penalty
                    walk(child, depth + 1)
                elif isinstance(child, ast.BoolOp):
                    # Each boolean operator adds complexity
                    cc += len(child.values) - 1
                    cognitive += len(child.values) - 1
                    walk(child, depth)
                elif isinstance(child, ast.Assert):
                    cc += 1
                    cognitive += 1
                    walk(child, depth)
                elif isinstance(child, (ast.With, ast.AsyncWith)):
                    walk(child, depth + 1)
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    # Nested function — adds nesting
                    cognitive += 1 + depth
                    walk(child, depth + 1)
                elif isinstance(child, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                    cognitive += 1 + depth
                    walk(child, depth + 1)
                elif isinstance(child, ast.IfExp):  # ternary
                    cc += 1
                    cognitive += 1 + depth
                    walk(child, depth)
                else:
                    walk(child, depth)

        walk(node)

        # Function length
        if hasattr(node, 'end_lineno') and node.end_lineno:
            length = node.end_lineno - node.lineno + 1
        else:
            length = 0

        return {
            "name": name,
            "file": str(filepath),
            "line": node.lineno,
            "cyclomatic": cc,
            "cognitive": cognitive,
            "length": length,
            "max_depth": max_depth,
            "params": len(node.args.args) + len(node.args.posonlyargs) + len(node.args.kwonlyargs),
        }

    def visit_FunctionDef(self, node):
        parent = ""
        # Check if inside a class
        for frame in self._stack if hasattr(self, '_stack') else []:
            if isinstance(frame, ast.ClassDef):
                parent = frame.name + "."
        name = parent + node.name if parent else node.name
        self.functions.append(self._analyze_function(node, name, self._filepath))
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef


def analyze_file(filepath: Path) -> list[dict]:
    """Analyze a single Python file."""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            source = f.read()
        tree = ast.parse(source, filename=str(filepath))
    except (SyntaxError, ValueError):
        return []

    visitor = ComplexityVisitor()
    visitor._filepath = filepath
    visitor._stack = []

    # Walk with class context
    def walk_with_context(node, visitor):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                visitor._stack = [child]
                for item in ast.iter_child_nodes(child):
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        visitor.visit_FunctionDef(item)
                    elif isinstance(item, ast.ClassDef):
                        walk_with_context(item, visitor)
                visitor._stack = []
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visitor._stack = []
                visitor.visit_FunctionDef(child)
            else:
                walk_with_context(child, visitor)

    walk_with_context(tree, visitor)
    return visitor.functions


def find_python_files(path: str) -> list[Path]:
    """Find all .py files, skipping common junk dirs."""
    skip = {'venv', '__pycache__', 'node_modules', '.git', 'env', '.tox', '.eggs', 'dist', 'build'}
    root = Path(path)
    if root.is_file():
        return [root]
    files = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in skip and not d.startswith('.')]
        for f in fns:
            if f.endswith('.py'):
                files.append(Path(dp) / f)
    return files


def grade(cc: int) -> str:
    """Letter grade for cyclomatic complexity."""
    if cc <= 5: return "A"
    if cc <= 10: return "B"
    if cc <= 20: return "C"
    if cc <= 50: return "D"
    return "F"


def main():
    parser = argparse.ArgumentParser(description="complexify — Python complexity analyzer")
    parser.add_argument("path", help="File or directory to analyze")
    parser.add_argument("--threshold", "-t", type=int, default=0, help="Only show functions above this CC")
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument("--sort", choices=["complexity", "cognitive", "length", "name"], default="complexity")
    parser.add_argument("--top", type=int, default=0, help="Show only top N")
    args = parser.parse_args()

    files = find_python_files(args.path)
    all_functions = []
    for f in files:
        all_functions.extend(analyze_file(f))

    # Filter
    if args.threshold > 0:
        all_functions = [f for f in all_functions if f["cyclomatic"] >= args.threshold]

    # Sort
    sort_key = {"complexity": "cyclomatic", "cognitive": "cognitive", "length": "length", "name": "name"}[args.sort]
    reverse = sort_key != "name"
    all_functions.sort(key=lambda x: x[sort_key], reverse=reverse)

    if args.top > 0:
        all_functions = all_functions[:args.top]

    if args.json:
        print(json.dumps(all_functions, indent=2))
        return

    if not all_functions:
        print("No functions found (or all below threshold).")
        return

    # Summary stats
    ccs = [f["cyclomatic"] for f in all_functions]
    avg_cc = sum(ccs) / len(ccs)
    max_cc = max(ccs)
    grades = {"A": 0, "B": 0, "C": 0, "D": 0, "F": 0}
    for cc in ccs:
        grades[grade(cc)] += 1

    print(f"📊 Complexity Analysis: {args.path}")
    print(f"   Files: {len(files)} | Functions: {len(all_functions)} | Avg CC: {avg_cc:.1f} | Max CC: {max_cc}")
    print(f"   Grades: {' | '.join(f'{g}:{n}' for g, n in grades.items() if n > 0)}")
    print()

    # Table
    print(f"  {'Function':<45} {'CC':>4} {'Cog':>4} {'Len':>4} {'Dep':>4} {'Grd':>4}")
    print(f"  {'─'*45} {'─'*4} {'─'*4} {'─'*4} {'─'*4} {'─'*4}")
    for f in all_functions:
        name = f["name"][:45]
        g = grade(f["cyclomatic"])
        marker = "🔴" if g in ("D", "F") else "🟡" if g == "C" else ""
        print(f"  {name:<45} {f['cyclomatic']:>4} {f['cognitive']:>4} {f['length']:>4} {f['max_depth']:>4}   {g} {marker}")


if __name__ == "__main__":
    main()
