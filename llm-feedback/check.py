"""Static check of a Query View against the Thing Model of its entity.

check(text, thing_models) returns (view_name, View, errors). The errors are written in the
terms of the language, so that a person or an LLM can act on them.
"""
import ast
import re
import sys
from pathlib import Path

import yaml
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).parent.parent / "views"))
from main import View, get_value_set  # noqa: E402

COMPARE = {m: (["Number"], "bool") for m in ("greaterThan", "lessThan", "greaterThanOrEqual", "lessThanOrEqual")}
METHODS = {
    "Coordinate": {"within": (["Polygon"], "bool"), "withinDistance": (["number", "Coordinate"], "bool")},
    "Polygon": {"within": (["Polygon"], "bool"), "contains": (["Coordinate|Polygon"], "bool")},
    "String": {"endsWith": (["String"], "bool"), "contains": (["String"], "bool")},
    "Number": COMPARE,
    "Boolean": {},
    "History": {"unique": ([], "History"), "count": ([], "number")},
}
for _name in ("Coordinate", "Polygon", "String", "Number", "Boolean"):
    METHODS[_name] = METHODS[_name] | {"equals": ([_name], "bool"), "notEquals": ([_name], "bool")}
LITERALS = {"String": "text", "Number": "number", "Boolean": "bool"}
TYPES = ("Coordinate", "Polygon", "String", "Number", "Boolean")


class Problem(Exception):
    pass


def interfaces_of(tm):
    """Return the query interfaces of the entity and the type that each one returns."""
    result = {}
    for name in tm.get("erdt:queryInterfaces", []):
        history = name.endswith("_history")
        attribute = name[4:-8] if history else name[4:]
        result[name] = "History" if history else get_value_set(tm["properties"][attribute])
    return result


def infer(node, names, interfaces):
    def sub(n):
        return infer(n, names, interfaces)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            return "bool"
        return "number" if isinstance(node.value, (int, float)) else "text"
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and sub(node.operand) == "number":
        return "number"
    if isinstance(node, ast.Name):
        if node.id not in names:
            raise Problem(f"'{node.id}' is not the entity nor a declared parameter")
        return names[node.id]
    if isinstance(node, (ast.BoolOp, ast.UnaryOp)):
        for value in node.values if isinstance(node, ast.BoolOp) else [node.operand]:
            if sub(value) != "bool":
                raise Problem(f"'{ast.unparse(value)}' is not a condition, so it cannot be combined with and, or, not")
        return "bool"
    if isinstance(node, ast.Compare):
        kinds = [sub(n) for n in [node.left, *node.comparators]]
        ordered = any(not isinstance(op, (ast.Eq, ast.NotEq)) for op in node.ops)
        if len(set(kinds)) > 1 or (ordered and kinds[0] != "number"):
            hint = "; compare Number values with greaterThan, lessThan..., and write constants as Number(80)" if "Number" in kinds else ""
            raise Problem(f"'{ast.unparse(node)}' compares {' with '.join(kinds)}{hint}")
        return "bool"
    if isinstance(node, ast.Call) and not node.keywords:
        kinds = [sub(a) for a in node.args]
        if isinstance(node.func, ast.Name):
            if node.func.id not in LITERALS or kinds != [LITERALS[node.func.id]]:
                raise Problem(f"'{ast.unparse(node)}' is not valid; constants are written as Number(80), String(\"text\"), or Boolean(True)")
            return node.func.id
        if isinstance(node.func, ast.Attribute):
            owner, method = sub(node.func.value), node.func.attr
            if owner == "entity":
                if method not in interfaces:
                    raise Problem(f"the entity has no query interface '{method}'; its query interfaces are: {', '.join(interfaces)}")
                expected, result = (["number"] if interfaces[method] == "History" else []), interfaces[method]
            else:
                if method not in METHODS.get(owner, {}):
                    raise Problem(f"{owner} has no operation '{method}'; its operations are: {', '.join(METHODS.get(owner, {})) or 'none'}")
                expected, result = METHODS[owner][method]
            if len(kinds) != len(expected) or any(k not in e.split("|") for k, e in zip(kinds, expected)):
                raise Problem(f"'{method}' expects ({', '.join(expected)}) and receives ({', '.join(kinds)})"
                              + ("; write constants as Number(80), String(\"text\"), or Boolean(True)" if set(kinds) & {"number", "text", "bool"} else ""))
            return result
    raise Problem(f"'{ast.unparse(node)}' is not part of the query language")


def check(text, thing_models):
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        return None, None, [f"the text is not valid YAML: {' '.join(str(error).split())}"]
    if not isinstance(data, dict) or len(data) != 1 or not isinstance(next(iter(data.values())), dict):
        return None, None, ["the text must contain exactly one view: its name and, under it, entity, permissions, parameters, and query"]
    name, body = next(iter(data.items()))
    if body.get("parameters", 0) is None:
        body.pop("parameters")
    try:
        view = View(**body)
    except (ValidationError, TypeError) as error:
        if not isinstance(error, ValidationError):
            return name, None, [str(error)]
        return name, None, [": ".join(filter(None, [".".join(map(str, e["loc"])), e["msg"]])) for e in error.errors()]
    errors = []
    if view.entity not in thing_models:
        return name, view, [f"the model has no entity '{view.entity}'; its entities are: {', '.join(thing_models)}"]
    interfaces = interfaces_of(thing_models[view.entity])
    for permission in view.permissions:
        if not permission.startswith(f"{view.entity}::") or permission.split("::")[1].lower().replace(" ", "_") not in interfaces:
            errors.append(f"the permission '{permission}' does not correspond to a query interface of {view.entity}; its query interfaces are: {', '.join(interfaces)}")
    names = {"entity": "entity"}
    for parameter in view.parameters:
        if parameter.type not in TYPES:
            errors.append(f"the parameter '{parameter.name}' has the unknown type '{parameter.type}'; the types are: {', '.join(TYPES)}")
        names[parameter.name] = parameter.type
    try:
        tree = ast.parse(view.get_query().strip(), mode="eval").body
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        errors += [f"the parameter '{p.name}' is not used in the query" for p in view.parameters if p.name not in used]
        if not errors and infer(tree, names, interfaces) != "bool":
            errors.append("the query must be a condition that is true or false for each entity")
    except SyntaxError as error:
        errors.append(f"the query has a syntax error: {error.msg}")
    except Problem as error:
        errors.append(str(error))
    return name, view, errors
