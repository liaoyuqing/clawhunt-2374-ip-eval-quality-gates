"""JSON Schema 通过率。

产出稿里带结构化字段（例如切片元信息、金句条目、章节清单）需要符合约定 Schema。
`通过率 = 通过校验的文档数 / 待校验文档总数`。
"""

from __future__ import annotations

from ..jsonschema_mini import validate


def validate_documents(documents: list, schema: dict) -> list[dict]:
    """逐份校验文档，返回逐份结果列表。"""
    results: list[dict] = []
    for index, doc in enumerate(documents or []):
        errors = validate(doc, schema)
        results.append({
            "index": index,
            "ok": not errors,
            "errors": errors[:5],
        })
    return results


def json_schema_pass_rate(documents: list, schema: dict) -> dict:
    """计算 JSON Schema 通过率。

    返回 `{"rate": float, "total": int, "passed": int, "failed": int,
    "failures": list[dict]}`。
    """
    results = validate_documents(documents, schema)
    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    failures = [r for r in results if not r["ok"]]
    rate = passed / total if total else 1.0
    return {
        "rate": round(rate, 6),
        "total": total,
        "passed": passed,
        "failed": len(failures),
        "failures": failures[:10],
    }
