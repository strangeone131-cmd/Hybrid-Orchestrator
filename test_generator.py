"""test_generator.py - turns test cases (data) into an xUnit test file (C#). Runs on the ZenBook (conductor side).

VERSION 1.0.2  (harness -> orchestrator, CR 48; 1.0.1 help text for the new folder layout, CR 22; milestone 3)

No AI and no guessing is involved: the same test cases always produce the same C# file. Gemini supplies the
test cases as plain data (JSON); this file does the typing. Standard library only.

TEST CASE FORMAT  (one JSON object per case; a list of them is stored per class in the database):
  {
    "name":   "trimmed name",            required. Words for the report; becomes part of the test's method name.
    "method": "Greet",                   required. The method to call (a valid C# name).
    "args":   ["  Bob "],               optional. Arguments, in order. Default: no arguments.
    "expected": "Hello, Bob!",           optional. The value the method must return. Leave it out to only check
                                         that the call works without an error (e.g. a void method).
    "expect_exception": "ArgumentException",  optional. The exact exception type the call must throw.
                                         (Then 'expected' is ignored.)
    "static": false,                     optional. true for a static method. Default false.
    "constructor_args": []               optional. Arguments for 'new Class(...)'. Default none.
  }
  Values may be: null, true/false, whole numbers, decimal numbers, text, or lists of these.
  A whole number is C# int (or long if too big); a number with a decimal point is C# double (compared to 6 places).
  To force another C# type, wrap the value:  {"$type": "decimal", "value": 2.5}   {"$type": "long", "value": 5}
  {"$type": "int[]", "value": [1, 2, 3]}   {"$type": "List<string>", "value": ["a", "b"]}
  (An empty list MUST use the wrapped form, because C# cannot guess its type.)

Command line (from C:\\AI\\Orchestrator\\code):
  python test_generator.py            prints the demo test file for the Greeter test cases and self-checks

CHANGELOG
---------
1.0.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\\AI\\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\\AI\\Harness\\code + C:\\AI\\Harness\\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.0.0  2026-11-24  new.
"""

import re
import sys
import json
import math
from typing import Any, Dict, List

TEST_NAMESPACE = "AttemptTests"

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NAMESPACE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
_TYPE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*(<[A-Za-z0-9_.,<>\[\] ?]+>)?(\[[,]*\])?\??$")

GREETER_TEST_CASES: List[Dict[str, Any]] = [
    {"name": "null name",       "method": "Greet", "args": [None],       "expected": "Hello, stranger!"},
    {"name": "empty name",      "method": "Greet", "args": [""],         "expected": "Hello, stranger!"},
    {"name": "spaces only",     "method": "Greet", "args": ["   "],      "expected": "Hello, stranger!"},
    {"name": "plain name",      "method": "Greet", "args": ["Ann"],      "expected": "Hello, Ann!"},
    {"name": "name with spaces", "method": "Greet", "args": ["  Bob "],  "expected": "Hello, Bob!"},
]


# ------------------------------------------------------------------ C# literals

def cs_string(text: str) -> str:
    out = ['"']
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 32 or ord(ch) == 127:
            out.append("\\u%04x" % ord(ch))
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def cs_literal(value: Any) -> str:
    """A C# expression for a JSON value."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value) if -2**31 <= value < 2**31 else f"{value}L"
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError("NaN and infinity are not supported as test values.")
        return repr(value)
    if isinstance(value, str):
        return cs_string(value)
    if isinstance(value, dict):
        if set(value.keys()) != {"$type", "value"}:
            raise ValueError("A wrapped value needs exactly the keys $type and value.")
        type_name = str(value["$type"]).strip()
        if not _TYPE.match(type_name):
            raise ValueError(f"'{type_name}' is not an allowed C# type name.")
        inner = value["value"]
        if isinstance(inner, list):
            items = ", ".join(cs_literal(v) for v in inner)
            return f"new {type_name} {{ {items} }}" if items else f"new {type_name} {{ }}"
        return f"({type_name}){cs_literal(inner)}"
    if isinstance(value, list):
        if not value:
            raise ValueError("An empty list must be written as {\"$type\": \"int[]\", \"value\": []} (C# cannot guess its type).")
        kinds = {type(v).__name__ for v in value}
        if len(kinds) > 1 and kinds != {"int", "float"}:
            raise ValueError("A list must contain values of one kind (use the wrapped form to be explicit).")
        return "new[] { " + ", ".join(cs_literal(v) for v in value) + " }"
    raise ValueError(f"Unsupported test value of kind {type(value).__name__}.")


def _args(values: Any, what: str) -> str:
    if values is None:
        return ""
    if not isinstance(values, list):
        raise ValueError(f"'{what}' must be a list.")
    return ", ".join(cs_literal(v) for v in values)


def _slug(text: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    return slug[:50] or "case"


# ------------------------------------------------------------------ the file

def _one_test(index: int, case: Dict[str, Any], class_name: str) -> str:
    if not isinstance(case, dict):
        raise ValueError(f"Test case {index} is not an object.")
    name = str(case.get("name", "")).strip()
    method = str(case.get("method", "")).strip()
    if not name:
        raise ValueError(f"Test case {index} has no name.")
    if not _IDENT.match(method):
        raise ValueError(f"Test case {index} ('{name}'): method '{method}' is not a valid C# name.")
    exc = case.get("expect_exception")
    if exc is not None and not _NAMESPACE.match(str(exc)):
        raise ValueError(f"Test case {index} ('{name}'): expect_exception '{exc}' is not a valid type name.")
    static = bool(case.get("static", False))
    ctor = _args(case.get("constructor_args"), "constructor_args")
    call_args = _args(case.get("args"), "args")
    test_name = f"{method}_{index:02d}_{_slug(name)}"

    lines = ["        [Fact]", f"        public void {test_name}()", "        {"]
    target_new = f"new {class_name}({ctor})"
    if exc:
        call = f"{class_name}.{method}({call_args})" if static else f"{target_new}.{method}({call_args})"
        lines.append(f"            Assert.Throws<{exc}>(() => {call});")
    else:
        if static:
            call = f"{class_name}.{method}({call_args})"
        else:
            lines.append(f"            var sut = {target_new};")
            call = f"sut.{method}({call_args})"
        if "expected" in case:
            expected = case["expected"]
            lines.append(f"            var actual = {call};")
            if expected is None:
                lines.append("            Assert.Null(actual);")
            elif isinstance(expected, float):
                lines.append(f"            Assert.Equal({cs_literal(expected)}, (double)actual, 6);")
            else:
                lines.append(f"            Assert.Equal({cs_literal(expected)}, actual);")
        else:
            lines.append(f"            {call};")
    lines.append("        }")
    return "\n".join(lines)


def generate_test_file(class_name: str, namespace: str, test_cases: List[Dict[str, Any]]) -> str:
    """The complete C# test file text. Raises ValueError (with a plain-words reason) for bad input."""
    if not _IDENT.match(class_name or ""):
        raise ValueError(f"class name '{class_name}' is not a valid C# name.")
    if namespace and not _NAMESPACE.match(namespace):
        raise ValueError(f"namespace '{namespace}' is not valid.")
    if not isinstance(test_cases, list) or not test_cases:
        raise ValueError("There are no test cases.")
    tests = [_one_test(i, c, class_name) for i, c in enumerate(test_cases, start=1)]
    head = [
        f"// Generated by test_generator.py for class {class_name}. Do not edit by hand: change the test cases instead.",
        "using System;",
        "using System.Collections.Generic;",
        "using Xunit;",
    ]
    if namespace:
        head.append(f"using {namespace};")
    body = [
        "",
        f"namespace {TEST_NAMESPACE}",
        "{",
        f"    public class {class_name}Tests",
        "    {",
        "\n\n".join(tests),
        "    }",
        "}",
        "",
    ]
    return "\n".join(head + body)


def parse_test_cases(text: str) -> List[Dict[str, Any]]:
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError("The test cases must be a JSON list.")
    return data


# ------------------------------------------------------------------ self-check

def _selftest() -> None:
    assert cs_string('a"b\\c\n') == '"a\\"b\\\\c\\n"'
    assert cs_literal(None) == "null" and cs_literal(True) == "true" and cs_literal(5) == "5"
    assert cs_literal(2**40) == "1099511627776L" and cs_literal(1.5) == "1.5"
    assert cs_literal({"$type": "int[]", "value": [1, 2]}) == "new int[] { 1, 2 }"
    assert cs_literal({"$type": "decimal", "value": 2.5}) == "(decimal)2.5"
    assert cs_literal([1, 2]) == "new[] { 1, 2 }"
    for bad in ([], [1, "a"], {"$type": "x;y", "value": 1}, float("nan"), {"x": 1}):
        try:
            cs_literal(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"should have refused {bad!r}")
    src = generate_test_file("Calc", "Demo", [
        {"name": "adds", "method": "Add", "args": [2, 3], "expected": 5},
        {"name": "divide by zero", "method": "Divide", "args": [1, 0], "expect_exception": "DivideByZeroException"},
        {"name": "static pi-ish", "method": "Half", "static": True, "args": [3.0], "expected": 1.5},
        {"name": "no check", "method": "Reset"},
        {"name": "null result", "method": "Find", "args": ["x"], "expected": None},
    ])
    assert src.count("[Fact]") == 5
    assert "Assert.Equal(5, actual);" in src
    assert "Assert.Throws<DivideByZeroException>(() => new Calc().Divide(1, 0));" in src
    assert "Assert.Equal(1.5, (double)actual, 6);" in src and "var actual = Calc.Half(3.0);" in src
    assert "sut.Reset();" in src and "Assert.Null(actual);" in src
    assert "using Demo;" in src and "public class CalcTests" in src
    names = re.findall(r"public void (\w+)\(", src)
    assert len(set(names)) == 5, names
    for bad in ([], [{"name": "", "method": "A"}], [{"name": "x", "method": "bad name"}]):
        try:
            generate_test_file("Calc", "", bad)
        except ValueError:
            pass
        else:
            raise AssertionError("should have refused bad cases")


if __name__ == "__main__":
    _selftest()
    print(generate_test_file("Greeter", "Demo", GREETER_TEST_CASES))
    print("// self-check passed", file=sys.stderr)
