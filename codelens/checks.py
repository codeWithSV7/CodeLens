"""Deterministic review checks. Nothing from a patch is imported or executed."""
from __future__ import annotations

import ast
from itertools import groupby
import re
import textwrap

from .diff import Row

# severity, category, title, explanation, action, regression test
RULES = {
    "PY101": ("high", "Correctness", "Mutable default argument",
              "Python creates the default object once. Mutating it can carry a previous caller’s data into the next call.",
              "Use None as the default and create a fresh collection inside the function when the argument is None.",
              "Call the function twice without the optional argument. Check that the second call starts with an empty collection."),
    "PY102": ("high", "Correctness", "Identity comparison with a literal",
              "The is operator compares object identity. Two values can be equal without being the same object.",
              "Compare values with == or !=. Keep identity checks for singletons such as None.",
              "Compare a literal with an equal value created at runtime."),
    "PY103": ("medium", "Reliability", "Broad exception handler",
              "This handler can catch unrelated failures and treat them as an expected outcome.",
              "Catch the specific exceptions you can recover from. Let unexpected errors propagate.",
              "Simulate an expected failure, then a programming error. Verify that only the expected failure is handled."),
    "PY104": ("medium", "Performance", "Repeated list lookup in a loop",
              "For n iterations and m list elements, repeated membership checks can take O(n × m) time.",
              "If the items are hashable and the list is stable, build a set before the loop for average O(n + m) total time and O(m) extra space.",
              "Compare outputs with empty, repeated and missing values, then benchmark increasing input sizes."),
    "PY105": ("low", "Style", "Equality check against None",
              "Custom equality methods can change the result of a comparison with None.",
              "Use is None or is not None to test for the singleton.",
              "Check None and a valid falsy value such as zero separately."),
    "PY106": ("high", "Correctness", "Return value of an in-place sort",
              "Python list.sort() updates a list in place and returns None.",
              "Use sorted(values) for a new list, or sort in place and use the original list.",
              "Pass an unsorted list and assert that the result contains the expected ordered elements."),
    "JS101": ("medium", "Correctness", "Implicit type coercion",
              "Loose equality can match values of different types.",
              "Normalize the input type and use === or !== if coercion is unintended.",
              "Check numeric zero, the string '0' and false."),
    "JS102": ("high", "Correctness", "Async work inside forEach",
              "forEach ignores each callback’s returned promise. The parent can finish before the work completes.",
              "Use for…of with await for ordered work, or await Promise.all(items.map(...)) for independent work.",
              "Use delayed callbacks and verify the parent resolves only after all expected updates."),
    "JV101": ("medium", "Correctness", "String comparison by reference",
              "Java compares object references with ==. Distinct String objects may have the same content.",
              "Use Objects.equals(left, right) for null-safe value comparison.",
              "Compare two separately constructed String instances with the same text."),
    "DBG01": ("low", "Maintenance", "Debug output in application code",
              "Console output can make normal operation noisy and make important messages harder to find.",
              "Remove temporary output or use the application logger at debug level.",
              "Run the normal path and check that the console contains only intended messages."),
}


def is_list_type(annotation):
    base = annotation.value if isinstance(annotation, ast.Subscript) else annotation
    return isinstance(base, ast.Name) and base.id in {"list", "List"}


def python_checks(block):
    """Use AST when a hunk is complete, with limited pattern fallback for fragments."""
    source = textwrap.dedent("\n".join(r.text for r in block))
    try:
        if len(source) > 50_000 or any(len(r.text) > 1800 for r in block):
            raise ValueError
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        for r in block:
            s = r.text.strip()
            if re.match(r"(?:async )?def \w+\(.*=\s*(?:\[\]|\{\}|set\(\))", s):
                yield r, "PY101"
            if re.match(r"except\s*(?:Exception(?: as \w+)?\s*)?:", s):
                yield r, "PY103"
            if re.match(r"(?:if|elif|while) .*(?:==|!=)\s*None\s*:", s):
                yield r, "PY105"
            if re.match(r"print\s*\(", s):
                yield r, "DBG01"
        return

    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    functions = (ast.FunctionDef, ast.AsyncFunctionDef)
    for node in ast.walk(tree):
        if isinstance(node, functions):
            for obj in node.args.defaults + node.args.kw_defaults:
                if isinstance(obj, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)) or (
                    isinstance(obj, ast.Call) and isinstance(obj.func, ast.Name) and obj.func.id in {"list", "dict", "set"}
                ):
                    yield block[obj.lineno - 1], "PY101"
        if isinstance(node, ast.ExceptHandler):
            if node.type is None or (isinstance(node.type, ast.Name) and node.type.id in {"Exception", "BaseException"}):
                if not any(isinstance(c, ast.Raise) for c in node.body):
                    yield block[node.lineno - 1], "PY103"
        if isinstance(node, ast.Compare):
            for left, op, right in zip([node.left] + node.comparators, node.ops, node.comparators):
                constants = [o.value for o in (left, right) if isinstance(o, ast.Constant)]
                row = block[right.lineno - 1]
                if isinstance(op, (ast.Is, ast.IsNot)) and any(type(v) in {int, float, str, bytes} for v in constants):
                    yield row, "PY102"
                if isinstance(op, (ast.Eq, ast.NotEq)) and None in constants:
                    yield row, "PY105"
                if isinstance(op, (ast.In, ast.NotIn)) and isinstance(right, ast.Name):
                    cursor, loop = parents.get(node), False
                    while cursor and not isinstance(cursor, functions):
                        loop |= isinstance(cursor, (ast.For, ast.While, ast.AsyncFor))
                        cursor = parents.get(cursor)
                    if loop and cursor:
                        for arg in cursor.args.args + cursor.args.kwonlyargs + cursor.args.posonlyargs:
                            if arg.arg == right.id and arg.annotation and is_list_type(arg.annotation):
                                yield row, "PY104"
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "print":
                yield block[node.lineno - 1], "DBG01"
            if (isinstance(node.func, ast.Attribute) and node.func.attr == "sort" and
                    isinstance(parents.get(node), (ast.Assign, ast.AnnAssign, ast.Return))):
                yield block[node.lineno - 1], "PY106"


def other_checks(row: Row):
    s = row.text.strip()
    if s.startswith(("//", "/*", "*")):
        return
    if row.language in {"JavaScript", "TypeScript"}:
        # Mask simple string literals before looking for comparisons.
        code = re.sub(r"""(['"`])(?:\\.|(?!\1)[^\\])*\1""", "STR", s).split("//")[0]
        if re.search(r"(?<![!=])(?:==|!=)(?!=)", code) and not re.search(r"[!=]=\s*null\b", code):
            yield row, "JS101"
        if re.search(r"\.forEach\(\s*async\b", code):
            yield row, "JS102"
        if re.search(r"\bconsole\.(log|debug)\s*\(", code):
            yield row, "DBG01"
    elif row.language == "Java":
        if re.search(r'(?:"\s*(?:==|!=)|(?:==|!=)\s*")', s):
            yield row, "JV101"
        if "System.out.print" in s:
            yield row, "DBG01"


def scan(rows):
    results = []
    seen = set()
    for _, group in groupby(rows, key=lambda row: row.hunk):
        block = [r for r in group if r.kind != "-"]
        if not block:
            continue
        candidates = python_checks(block) if block[0].language == "Python" else (
            pair for row in block for pair in other_checks(row))
        for r, rule in candidates:
            key = r.path, r.line, rule
            if r.kind != "+" or key in seen:
                continue
            seen.add(key)
            level, category, title, why, fix, test = RULES[rule]
            results.append(dict(path=r.path, line=r.line, rule=rule, source="Checks", severity=level,
                                category=category, title=title, why=why, fix=fix, test=test))
    return results
