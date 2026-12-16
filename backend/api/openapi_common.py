"""Small helpers shared by OpenAPI path definition modules."""

from __future__ import annotations

from typing import Any, Dict, Optional


def schema_ref(name: str) -> Dict[str, str]:
    return {"$ref": f"#/components/schemas/{name}"}


def json_response(
    description: str,
    schema: Optional[Any] = None,
    example: Optional[Any] = None,
) -> Dict[str, Any]:
    """Build an OpenAPI 3 JSON response object."""
    response: Dict[str, Any] = {"description": description}
    media: Dict[str, Any] = {}
    if schema is not None:
        media["schema"] = schema_ref(schema) if isinstance(schema, str) else schema
    if example is not None:
        media["example"] = example
    if media:
        response["content"] = {"application/json": media}
    return response


def error_response(description: str) -> Dict[str, Any]:
    return json_response(description, "ErrorResponse")


def json_request_body(
    schema: str,
    example: Optional[Any] = None,
    required: bool = True,
) -> Dict[str, Any]:
    media: Dict[str, Any] = {"schema": schema_ref(schema)}
    if example is not None:
        media["example"] = example
    return {
        "required": required,
        "content": {"application/json": media},
    }


def query_param(
    name: str,
    description: str,
    required: bool = False,
    param_type: str = "string",
    example: Optional[Any] = None,
    enum: Optional[list] = None,
) -> Dict[str, Any]:
    schema: Dict[str, Any] = {"type": param_type}
    if enum:
        schema["enum"] = enum
    if example is not None:
        schema["example"] = example
    return {
        "name": name,
        "in": "query",
        "required": required,
        "description": description,
        "schema": schema,
    }


def path_param(
    name: str,
    description: str,
    param_type: str = "string",
    example: Optional[Any] = None,
) -> Dict[str, Any]:
    schema: Dict[str, Any] = {"type": param_type}
    if example is not None:
        schema["example"] = example
    return {
        "name": name,
        "in": "path",
        "required": True,
        "description": description,
        "schema": schema,
    }


__all__ = [
    "error_response",
    "json_request_body",
    "json_response",
    "path_param",
    "query_param",
    "schema_ref",
]
