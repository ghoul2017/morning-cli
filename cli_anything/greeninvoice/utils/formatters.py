"""Output formatters for CLI results."""
from __future__ import annotations

import csv
import io
import json
from typing import Any, Iterable

from rich.console import Console
from rich.table import Table


OutputFormat = str


def format_success(op: str, data: Any, output_format: OutputFormat) -> str:
    """Format a successful command result."""
    if output_format == "json":
        return json.dumps({"ok": True, "op": op, "data": data}, ensure_ascii=False, indent=2)
    if output_format == "csv":
        return format_csv(data)
    if output_format == "yaml":
        return format_yaml(data)
    return format_table(data)


def format_csv(data: Any) -> str:
    """Format data as CSV using top-level keys as columns."""
    rows = _rows_from_data(data)
    columns = _columns_for_rows(rows)

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({column: _cell_value(row.get(column)) for column in columns})
    return output.getvalue()


def format_yaml(data: Any) -> str:
    """Format data as a small YAML subset without an extra runtime dependency."""
    return _yaml_value(data).rstrip() + "\n"


def format_table(data: Any) -> str:
    """Format data as a rich table."""
    rows = _rows_from_data(data)
    if not rows:
        return "No rows\n"

    columns = _columns_for_rows(rows)
    table = Table(show_header=True, header_style="bold")
    for column in columns:
        table.add_column(str(column))

    for row in rows:
        table.add_row(*[_cell_value(row.get(column)) for column in columns])

    output = io.StringIO()
    console = Console(
        file=output,
        force_terminal=False,
        color_system=None,
        width=120,
        highlight=False,
    )
    console.print(table)
    return output.getvalue()


def _rows_from_data(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        if not data:
            return []
        if all(isinstance(item, dict) for item in data):
            return [dict(item) for item in data]
        return [{"value": item} for item in data]

    if isinstance(data, dict):
        if data and all(_is_scalar(value) for value in data.values()):
            return [dict(data)]
        return [{"key": key, "value": value} for key, value in data.items()]

    return [{"value": data}]


def _columns_for_rows(rows: Iterable[dict[str, Any]]) -> list[str]:
    columns: list[str] = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    return columns or ["value"]


def _cell_value(value: Any) -> str:
    if value is None:
        return ""
    if _is_scalar(value):
        return str(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _is_scalar(value: Any) -> bool:
    return value is None or isinstance(value, (str, int, float, bool))


def _is_empty_container(value: Any) -> bool:
    return isinstance(value, (dict, list)) and not value


def _yaml_value(value: Any, indent: int = 0) -> str:
    prefix = " " * indent
    if isinstance(value, dict):
        if not value:
            return f"{prefix}{{}}"
        lines = []
        for key, child in value.items():
            if _is_scalar(child) or _is_empty_container(child):
                lines.append(f"{prefix}{key}: {_yaml_scalar(child)}")
            else:
                lines.append(f"{prefix}{key}:")
                lines.append(_yaml_value(child, indent + 2))
        return "\n".join(lines)

    if isinstance(value, list):
        if not value:
            return f"{prefix}[]"
        lines = []
        for item in value:
            if _is_scalar(item):
                lines.append(f"{prefix}- {_yaml_scalar(item)}")
            elif isinstance(item, dict) and item:
                first = True
                for key, child in item.items():
                    bullet = "- " if first else "  "
                    if _is_scalar(child):
                        lines.append(f"{prefix}{bullet}{key}: {_yaml_scalar(child)}")
                    else:
                        lines.append(f"{prefix}{bullet}{key}:")
                        lines.append(_yaml_value(child, indent + 4))
                    first = False
            else:
                lines.append(f"{prefix}-")
                lines.append(_yaml_value(item, indent + 2))
        return "\n".join(lines)

    return f"{prefix}{_yaml_scalar(value)}"


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, dict) and not value:
        return "{}"
    if isinstance(value, list) and not value:
        return "[]"

    text = str(value)
    if not text:
        return '""'
    if any(char in text for char in ":#[]{}&*!|>'\"%@`\n\r,"):
        return json.dumps(text, ensure_ascii=False)
    return text
