"""极简 JSON Schema 校验器（draft-07 常用子集，纯标准库）。

支持关键字：$ref（本地）、type、required、properties、additionalProperties、items、
enum、const、minimum、maximum、exclusiveMinimum、exclusiveMaximum、multipleOf、
minLength、maxLength、pattern、minItems、maxItems、uniqueItems、
allOf、anyOf、oneOf、not、minProperties、maxProperties。

不依赖第三方包，保证干净副本里 `python -m ip_eval` 直接可跑。
"""

from __future__ import annotations

import re
from typing import Any

JSON_TYPES = ("object", "array", "string", "integer", "number", "boolean", "null")


class SchemaError(Exception):
    """Schema 本身不合法（不是数据不合法）。"""


def type_name(instance: Any) -> str:
    if instance is None:
        return "null"
    if isinstance(instance, bool):
        return "boolean"
    if isinstance(instance, int):
        return "integer"
    if isinstance(instance, float):
        return "number"
    if isinstance(instance, str):
        return "string"
    if isinstance(instance, list):
        return "array"
    if isinstance(instance, dict):
        return "object"
    return type(instance).__name__


def _is_type(instance: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(instance, dict)
    if expected == "array":
        return isinstance(instance, list)
    if expected == "string":
        return isinstance(instance, str)
    if expected == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if expected == "number":
        return isinstance(instance, (int, float)) and not isinstance(instance, bool)
    if expected == "boolean":
        return isinstance(instance, bool)
    if expected == "null":
        return instance is None
    raise SchemaError(f"未知的 type 关键字取值：{expected}")


def _resolve_ref(ref: str, root: dict) -> dict:
    if ref == "#":
        return root
    if not ref.startswith("#/"):
        raise SchemaError(f"仅支持文档内 $ref，收到：{ref}")
    node: Any = root
    for raw in ref[2:].split("/"):
        part = raw.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            raise SchemaError(f"无法解析 $ref：{ref}")
        node = node[part]
    if not isinstance(node, dict):
        raise SchemaError(f"$ref 指向的不是对象：{ref}")
    return node


def validate(instance: Any, schema: dict, root: dict | None = None) -> list[str]:
    """返回错误列表，空列表表示通过。"""
    if root is None:
        root = schema
    return _validate(instance, schema, root, "$")


def _validate(instance: Any, schema: Any, root: dict, path: str) -> list[str]:
    if schema is True:
        return []
    if schema is False:
        return [f"{path}: 该位置不允许任何值"]
    if not isinstance(schema, dict):
        raise SchemaError(f"{path}: schema 必须是对象")

    if "$ref" in schema:
        target = _resolve_ref(schema["$ref"], root)
        return _validate(instance, target, root, path)

    errors: list[str] = []

    expected = schema.get("type")
    if expected is not None:
        candidates = expected if isinstance(expected, list) else [expected]
        for cand in candidates:
            if cand not in JSON_TYPES:
                raise SchemaError(f"{path}: 未知的 type 取值 {cand}")
        if not any(_is_type(instance, cand) for cand in candidates):
            errors.append(f"{path}: 期望类型 {candidates}，实际 {type_name(instance)}")
            return errors

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: 期望常量 {schema['const']!r}")

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: 取值不在枚举 {schema['enum']!r} 中")

    for sub in schema.get("allOf", []) or []:
        errors.extend(_validate(instance, sub, root, path))

    if "anyOf" in schema and schema["anyOf"]:
        if not any(not _validate(instance, sub, root, path) for sub in schema["anyOf"]):
            errors.append(f"{path}: 不满足 anyOf 的任何一个分支")

    if "oneOf" in schema and schema["oneOf"]:
        hits = sum(1 for sub in schema["oneOf"] if not _validate(instance, sub, root, path))
        if hits != 1:
            errors.append(f"{path}: oneOf 命中 {hits} 个分支，要求恰好 1 个")

    if "not" in schema and not _validate(instance, schema["not"], root, path):
        errors.append(f"{path}: 不允许匹配 not 子模式")

    if isinstance(instance, dict):
        errors.extend(_validate_object(instance, schema, root, path))
    elif isinstance(instance, list):
        errors.extend(_validate_array(instance, schema, root, path))
    elif isinstance(instance, str):
        errors.extend(_validate_string(instance, schema, path))
    elif isinstance(instance, (int, float)) and not isinstance(instance, bool):
        errors.extend(_validate_number(instance, schema, path))

    return errors


def _validate_object(instance: dict, schema: dict, root: dict, path: str) -> list[str]:
    errors: list[str] = []
    for name in schema.get("required", []) or []:
        if name not in instance:
            errors.append(f"{path}: 缺少必填字段 '{name}'")
    props = schema.get("properties", {}) or {}
    additional = schema.get("additionalProperties", True)
    for key, value in instance.items():
        child = f"{path}.{key}"
        if key in props:
            errors.extend(_validate(value, props[key], root, child))
        elif additional is False:
            errors.append(f"{path}: 不允许的额外字段 '{key}'")
        elif isinstance(additional, dict):
            errors.extend(_validate(value, additional, root, child))
    if "minProperties" in schema and len(instance) < schema["minProperties"]:
        errors.append(f"{path}: 字段数少于 minProperties")
    if "maxProperties" in schema and len(instance) > schema["maxProperties"]:
        errors.append(f"{path}: 字段数多于 maxProperties")
    return errors


def _validate_array(instance: list, schema: dict, root: dict, path: str) -> list[str]:
    errors: list[str] = []
    items = schema.get("items")
    if isinstance(items, list):
        for idx, value in enumerate(instance):
            if idx < len(items):
                errors.extend(_validate(value, items[idx], root, f"{path}[{idx}]"))
    elif isinstance(items, dict):
        for idx, value in enumerate(instance):
            errors.extend(_validate(value, items, root, f"{path}[{idx}]"))
    if "minItems" in schema and len(instance) < schema["minItems"]:
        errors.append(f"{path}: 元素数少于 minItems")
    if "maxItems" in schema and len(instance) > schema["maxItems"]:
        errors.append(f"{path}: 元素数多于 maxItems")
    if schema.get("uniqueItems"):
        seen = []
        for value in instance:
            if value in seen:
                errors.append(f"{path}: 元素不满足 uniqueItems")
                break
            seen.append(value)
    return errors


def _validate_string(instance: str, schema: dict, path: str) -> list[str]:
    errors: list[str] = []
    if "minLength" in schema and len(instance) < schema["minLength"]:
        errors.append(f"{path}: 字符串长度小于 minLength")
    if "maxLength" in schema and len(instance) > schema["maxLength"]:
        errors.append(f"{path}: 字符串长度大于 maxLength")
    pattern = schema.get("pattern")
    if pattern is not None and re.search(pattern, instance) is None:
        errors.append(f"{path}: 字符串不匹配 pattern")
    return errors


def _validate_number(instance: float, schema: dict, path: str) -> list[str]:
    errors: list[str] = []
    if "minimum" in schema and instance < schema["minimum"]:
        errors.append(f"{path}: 数值小于 minimum")
    if "maximum" in schema and instance > schema["maximum"]:
        errors.append(f"{path}: 数值大于 maximum")
    if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
        errors.append(f"{path}: 数值不大于 exclusiveMinimum")
    if "exclusiveMaximum" in schema and instance >= schema["exclusiveMaximum"]:
        errors.append(f"{path}: 数值不小于 exclusiveMaximum")
    multiple = schema.get("multipleOf")
    if multiple and abs(instance / multiple - round(instance / multiple)) > 1e-9:
        errors.append(f"{path}: 数值不是 multipleOf 的整数倍")
    return errors
