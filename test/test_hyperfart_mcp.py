#!/usr/bin/env python3
"""Stdio protocol checks for the hyperfart-mcp server."""

from __future__ import annotations

import fcntl
import json
import math
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BINARY = ROOT / "bin" / "hyperfart-mcp"
EXPECTED_VERSION = "hyperfart-mcp 0.1.0\n"
PROTOCOL_VERSION = "2026-07-28"
CLIENT_INFO = {"name": "test-client", "version": "1.0.0"}
META = {
    "io.modelcontextprotocol/protocolVersion": PROTOCOL_VERSION,
    "io.modelcontextprotocol/clientInfo": CLIENT_INFO,
    "io.modelcontextprotocol/clientCapabilities": {},
}
EXPECTED_METRICS = [
    {"name": "time_wall_clock", "label": "Wall Time", "unit": "second", "kind": "time"},
    {"name": "time_cpu", "label": "CPU time", "unit": "second", "kind": "time"},
    {"name": "time_user", "label": "User time", "unit": "second", "kind": "time"},
    {"name": "time_system", "label": "System time", "unit": "second", "kind": "time"},
    {"name": "memory_peak_resident", "label": "Memory", "unit": "byte", "kind": "memory"},
    {"name": "cpu_cycles", "label": "CPU cycles", "unit": "count", "kind": "counter"},
    {"name": "instructions", "label": "Instructions", "unit": "count", "kind": "counter"},
    {"name": "cache_references", "label": "Cache references", "unit": "count", "kind": "counter"},
    {"name": "cache_misses", "label": "Cache misses", "unit": "count", "kind": "counter"},
    {"name": "branch_misses", "label": "Branch misses", "unit": "count", "kind": "counter"},
]
EXPORT_SCHEMA_URI = "hyperfart://schema/export-json/v2"
PLOT_SCHEMA_URI = "hyperfart://schema/plot-summary/v1"
BENCHMARK_SCHEMA_URI = "hyperfart://schema/mcp-benchmark-result/v1"
BENCHMARK_RESULT_URI = "hyperfart://result/benchmark/v1"
EXPORT_SCHEMA_TEXT = '''{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "hyperfart://schema/export-json/v2",
  "title": "hyperfart --export-json schema version 2",
  "type": "object",
  "required": ["schema_version", "metadata", "primary_metric", "results"],
  "additionalProperties": false,
  "properties": {
    "schema_version": {"const": 2},
    "metadata": {
      "type": "object",
      "required": ["hyperfart_version", "start_time", "platform"],
      "additionalProperties": false,
      "properties": {
        "hyperfart_version": {"type": "string"},
        "start_time": {"type": "string"},
        "platform": {
          "type": "object",
          "required": ["os", "architecture"],
          "additionalProperties": false,
          "properties": {
            "os": {"type": "string"},
            "architecture": {"type": "string"}
          }
        }
      }
    },
    "primary_metric": {"type": "string"},
    "results": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["command", "measurements", "summary"],
        "additionalProperties": false,
        "properties": {
          "command": {"type": "string"},
          "name": {"type": "string"},
          "measurements": {
            "type": "array",
            "items": {
              "type": "object",
              "required": [
                "time_wall_clock", "time_cpu", "time_user",
                "time_system", "memory_peak_resident", "exit_code"
              ],
              "additionalProperties": false,
              "properties": {
                "time_wall_clock": {"$ref": "#/$defs/time_value"},
                "time_cpu": {"$ref": "#/$defs/time_value"},
                "time_user": {"$ref": "#/$defs/time_value"},
                "time_system": {"$ref": "#/$defs/time_value"},
                "memory_peak_resident": {"$ref": "#/$defs/memory_value"},
                "cpu_cycles": {"$ref": "#/$defs/counter_value"},
                "instructions": {"$ref": "#/$defs/counter_value"},
                "cache_references": {"$ref": "#/$defs/counter_value"},
                "cache_misses": {"$ref": "#/$defs/counter_value"},
                "branch_misses": {"$ref": "#/$defs/counter_value"},
                "exit_code": {"type": "integer", "minimum": 0}
              }
            }
          },
          "parameters": {
            "type": "object",
            "additionalProperties": {
              "type": "object",
              "required": ["value"],
              "additionalProperties": false,
              "properties": {"value": {"type": "string"}}
            }
          },
          "environment": {
            "type": "object",
            "additionalProperties": {"type": "string"}
          },
          "summary": {
            "type": "object",
            "additionalProperties": false,
            "properties": {
              "branch_misses": {"$ref": "#/$defs/counter_summary"},
              "cache_misses": {"$ref": "#/$defs/counter_summary"},
              "cache_references": {"$ref": "#/$defs/counter_summary"},
              "cpu_cycles": {"$ref": "#/$defs/counter_summary"},
              "instructions": {"$ref": "#/$defs/counter_summary"},
              "memory_peak_resident": {"$ref": "#/$defs/memory_summary"},
              "time_cpu": {"$ref": "#/$defs/time_summary"},
              "time_system": {"$ref": "#/$defs/time_summary"},
              "time_user": {"$ref": "#/$defs/time_summary"},
              "time_wall_clock": {"$ref": "#/$defs/time_summary"}
            }
          }
        }
      }
    }
  },
  "$defs": {
    "time_value": {"type": "object", "required": ["value", "unit"],
      "additionalProperties": false,
      "properties": {"value": {"type": "number"}, "unit": {"const": "second"}}},
    "memory_value": {"type": "object", "required": ["value", "unit"],
      "additionalProperties": false,
      "properties": {"value": {"type": "number"}, "unit": {"const": "byte"}}},
    "counter_value": {"type": "object", "required": ["value"],
      "additionalProperties": false,
      "properties": {"value": {"type": "integer"}}},
    "time_summary": {"type": "object", "required":
      ["unit", "count", "mean", "stddev", "median", "min", "max"],
      "additionalProperties": false,
      "properties": {"unit": {"const": "second"},
      "count": {"type": "integer", "minimum": 1},
      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},
      "median": {"type": "number"}, "min": {"type": "number"},
      "max": {"type": "number"}}},
    "memory_summary": {"type": "object", "required":
      ["unit", "count", "mean", "stddev", "median", "min", "max"],
      "additionalProperties": false,
      "properties": {"unit": {"const": "byte"},
      "count": {"type": "integer", "minimum": 1},
      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},
      "median": {"type": "number"}, "min": {"type": "number"},
      "max": {"type": "number"}}},
    "counter_summary": {"type": "object", "required":
      ["count", "mean", "stddev", "median", "min", "max"],
      "additionalProperties": false,
      "properties": {"count": {"type": "integer", "minimum": 1},
      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},
      "median": {"type": "number"}, "min": {"type": "number"},
      "max": {"type": "number"}}}
  }
}'''
PLOT_SCHEMA_TEXT = '''{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "hyperfart://schema/plot-summary/v1",
  "title": "hyperfart-plot --summary-json schema hyperfart-plot-summary/v1",
  "type": "object",
  "required": ["schema", "tool", "tool_version", "files"],
  "additionalProperties": false,
  "properties": {
    "schema": {"const": "hyperfart-plot-summary/v1"},
    "tool": {"const": "hyperfart-plot"},
    "tool_version": {"const": "0.1.0"},
    "files": {"type": "array", "items": {"$ref": "#/$defs/file"}},
    "comparison": {
      "type": "object",
      "required": ["metric", "metric_label", "commands", "files"],
      "additionalProperties": false,
      "properties": {
        "metric": {"type": "string"},
        "metric_label": {"type": "string"},
        "commands": {"type": "array", "items": {"type": "string"}},
        "files": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["path", "label", "means"],
            "additionalProperties": false,
            "properties": {
              "path": {"type": "string"},
              "label": {"type": "string"},
              "means": {"type": "array", "items": {"type": "number"}}
            }
          }
        }
      }
    },
    "parametrized": {
      "type": "object",
      "required": ["metric", "metric_label", "parameter_name", "files"],
      "additionalProperties": false,
      "properties": {
        "metric": {"type": "string"},
        "metric_label": {"type": "string"},
        "parameter_name": {"type": "string"},
        "files": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["path", "label", "points"],
            "additionalProperties": false,
            "properties": {
              "path": {"type": "string"},
              "label": {"type": "string"},
              "points": {
                "type": "array",
                "items": {
                  "type": "object",
                  "required": ["display_name", "parameter", "mean", "stddev"],
                  "additionalProperties": false,
                  "properties": {
                    "display_name": {"type": "string"},
                    "parameter": {"type": "number"},
                    "mean": {"type": "number"},
                    "stddev": {"type": "number"}
                  }
                }
              }
            }
          }
        }
      }
    }
  },
  "$defs": {
    "file": {
      "type": "object",
      "required": ["path", "schema_version", "version_provider",
        "version", "metric", "metric_label", "commands"],
      "additionalProperties": false,
      "properties": {
        "path": {"type": "string"},
        "schema_version": {"type": "integer"},
        "version_provider": {"type": "string"},
        "version": {"type": "string"},
        "metric": {"type": "string"},
        "metric_label": {"type": "string"},
        "commands": {"type": "array", "items": {"$ref": "#/$defs/command"}}
      }
    },
    "command": {
      "type": "object",
      "required": ["index", "display_name", "count", "mean", "stddev",
        "median", "min", "max", "ci95_lower", "ci95_upper",
        "outliers", "percentiles", "welch", "cohens_d"],
      "additionalProperties": false,
      "properties": {
        "index": {"type": "integer"},
        "display_name": {"type": "string"},
        "count": {"type": "integer"},
        "mean": {"type": "number"},
        "stddev": {"type": "number"},
        "median": {"type": "number"},
        "min": {"type": "number"},
        "max": {"type": "number"},
        "ci95_lower": {"type": ["number", "null"]},
        "ci95_upper": {"type": ["number", "null"]},
        "outliers": {"type": "integer"},
        "percentiles": {
          "type": "object",
          "required": ["p05", "p25", "p75", "p95", "iqr"],
          "additionalProperties": false,
          "properties": {
            "p05": {"type": "number"},
            "p25": {"type": "number"},
            "p75": {"type": "number"},
            "p95": {"type": "number"},
            "iqr": {"type": "number"}
          }
        },
        "welch": {"oneOf": [{"type": "null"}, {"type": "object",
          "required": ["t", "df", "p"], "additionalProperties": false,
          "properties": {"t": {"type": "number"}, "df": {"type": "number"},
          "p": {"type": "number"}}}]},
        "cohens_d": {"type": ["number", "null"]}
      }
    }
  }
}'''
BENCHMARK_SCHEMA_TEXT = '''{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "hyperfart://schema/mcp-benchmark-result/v1",
  "title": "hyperfart-mcp benchmark result schema version 1",
  "type": "object",
  "required": ["metadata", "export"],
  "additionalProperties": false,
  "properties": {
    "metadata": {"$ref": "#/$defs/metadata"},
    "export": {"$ref": "#/$defs/export_document"}
  },
  "$defs": {
    "load_sample": {
      "type": "object",
      "required": ["load1", "load5", "load15", "running", "total", "lastPid"],
      "additionalProperties": false,
      "properties": {
        "load1": {"type": "number"},
        "load5": {"type": "number"},
        "load15": {"type": "number"},
        "running": {"type": "integer"},
        "total": {"type": "integer"},
        "lastPid": {"type": "integer"}
      }
    },
    "host_load": {
      "type": "object",
      "required": ["source", "before", "after"],
      "additionalProperties": false,
      "properties": {
        "source": {"oneOf": [{"const": "/proc/loadavg"}, {"type": "null"}]},
        "before": {"oneOf": [{"type": "null"}, {"$ref": "#/$defs/load_sample"}]},
        "after": {"oneOf": [{"type": "null"}, {"$ref": "#/$defs/load_sample"}]}
      }
    },
    "parameter": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name"],
      "properties": {
        "name": {"type": "string", "minLength": 1, "maxLength": 64},
        "values": {
          "type": "array",
          "minItems": 1,
          "maxItems": 100,
          "items": {"type": "string", "minLength": 1, "maxLength": 256}
        },
        "min": {"type": "string", "minLength": 1, "maxLength": 64},
        "max": {"type": "string", "minLength": 1, "maxLength": 64},
        "step": {"type": "string", "minLength": 1, "maxLength": 64}
      }
    },
    "metadata": {
      "type": "object",
      "required": ["command", "runs", "warmup", "timeoutSeconds", "elapsedSeconds", "hostLoad"],
      "additionalProperties": false,
      "properties": {
        "command": {"type": "string", "minLength": 1, "maxLength": 4096},
        "runs": {"type": "integer", "minimum": 1, "maximum": 1000},
        "warmup": {"type": "integer", "minimum": 0, "maximum": 1000},
        "timeoutSeconds": {"type": "integer", "minimum": 1, "maximum": 60},
        "shell": {"type": "string", "minLength": 1, "maxLength": 2048},
        "env": {"type": "string", "minLength": 1, "maxLength": 4096},
        "metrics": {"type": "string", "minLength": 1, "maxLength": 1024},
        "parameters": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"$ref": "#/$defs/parameter"}},
        "ignoreFailure": {"type": "string", "minLength": 1, "maxLength": 256},
        "commandName": {"type": "string", "minLength": 1, "maxLength": 1024},
        "elapsedSeconds": {"type": "number", "minimum": 0},
        "prepare": {"type": "string", "minLength": 1, "maxLength": 2048},
        "setup": {"type": "string", "minLength": 1, "maxLength": 2048},
        "conclude": {"type": "string", "minLength": 1, "maxLength": 2048},
        "cleanup": {"type": "string", "minLength": 1, "maxLength": 2048},
        "hostLoad": {"$ref": "#/$defs/host_load"}
      }
    },
    "export_document": {
      "type": "object",
      "required": ["schema_version", "metadata", "primary_metric", "results"],
      "additionalProperties": false,
      "properties": {
        "schema_version": {"const": 2},
        "metadata": {
          "type": "object",
          "required": ["hyperfart_version", "start_time", "platform"],
          "additionalProperties": false,
          "properties": {
            "hyperfart_version": {"type": "string"},
            "start_time": {"type": "string"},
            "platform": {
              "type": "object",
              "required": ["os", "architecture"],
              "additionalProperties": false,
              "properties": {
                "os": {"type": "string"},
                "architecture": {"type": "string"}
              }
            }
          }
        },
        "primary_metric": {"type": "string"},
        "results": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["command", "measurements", "summary"],
            "additionalProperties": false,
            "properties": {
              "command": {"type": "string"},
              "name": {"type": "string"},
              "measurements": {
                "type": "array",
                "items": {
                  "type": "object",
                  "required": [
                    "time_wall_clock", "time_cpu", "time_user",
                    "time_system", "memory_peak_resident", "exit_code"
                  ],
                  "additionalProperties": false,
                  "properties": {
                    "time_wall_clock": {"$ref": "#/$defs/time_value"},
                    "time_cpu": {"$ref": "#/$defs/time_value"},
                    "time_user": {"$ref": "#/$defs/time_value"},
                    "time_system": {"$ref": "#/$defs/time_value"},
                    "memory_peak_resident": {"$ref": "#/$defs/memory_value"},
                    "cpu_cycles": {"$ref": "#/$defs/counter_value"},
                    "instructions": {"$ref": "#/$defs/counter_value"},
                    "cache_references": {"$ref": "#/$defs/counter_value"},
                    "cache_misses": {"$ref": "#/$defs/counter_value"},
                    "branch_misses": {"$ref": "#/$defs/counter_value"},
                    "exit_code": {"type": "integer", "minimum": 0}
                  }
                }
              },
              "parameters": {
                "type": "object",
                "additionalProperties": {
                  "type": "object",
                  "required": ["value"],
                  "additionalProperties": false,
                  "properties": {"value": {"type": "string"}}
                }
              },
              "environment": {
                "type": "object",
                "additionalProperties": {"type": "string"}
              },
              "summary": {
                "type": "object",
                "additionalProperties": false,
                "properties": {
                  "branch_misses": {"$ref": "#/$defs/counter_summary"},
                  "cache_misses": {"$ref": "#/$defs/counter_summary"},
                  "cache_references": {"$ref": "#/$defs/counter_summary"},
                  "cpu_cycles": {"$ref": "#/$defs/counter_summary"},
                  "instructions": {"$ref": "#/$defs/counter_summary"},
                  "memory_peak_resident": {"$ref": "#/$defs/memory_summary"},
                  "time_cpu": {"$ref": "#/$defs/time_summary"},
                  "time_system": {"$ref": "#/$defs/time_summary"},
                  "time_user": {"$ref": "#/$defs/time_summary"},
                  "time_wall_clock": {"$ref": "#/$defs/time_summary"}
                }
              }
            }
          }
        }
      }
    },
    "time_value": {"type": "object", "required": ["value", "unit"],
      "additionalProperties": false,
      "properties": {"value": {"type": "number"}, "unit": {"const": "second"}}},
    "memory_value": {"type": "object", "required": ["value", "unit"],
      "additionalProperties": false,
      "properties": {"value": {"type": "number"}, "unit": {"const": "byte"}}},
    "counter_value": {"type": "object", "required": ["value"],
      "additionalProperties": false,
      "properties": {"value": {"type": "integer"}}},
    "time_summary": {"type": "object", "required":
      ["unit", "count", "mean", "stddev", "median", "min", "max"],
      "additionalProperties": false,
      "properties": {"unit": {"const": "second"},
      "count": {"type": "integer", "minimum": 1},
      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},
      "median": {"type": "number"}, "min": {"type": "number"},
      "max": {"type": "number"}}},
    "memory_summary": {"type": "object", "required":
      ["unit", "count", "mean", "stddev", "median", "min", "max"],
      "additionalProperties": false,
      "properties": {"unit": {"const": "byte"},
      "count": {"type": "integer", "minimum": 1},
      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},
      "median": {"type": "number"}, "min": {"type": "number"},
      "max": {"type": "number"}}},
    "counter_summary": {"type": "object", "required":
      ["count", "mean", "stddev", "median", "min", "max"],
      "additionalProperties": false,
      "properties": {"count": {"type": "integer", "minimum": 1},
      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},
      "median": {"type": "number"}, "min": {"type": "number"},
      "max": {"type": "number"}}}
  }
}'''
EXPECTED_RESOURCES = [
    {
        "uri": EXPORT_SCHEMA_URI,
        "name": "export-json-schema-v2",
        "title": "Export JSON schema version 2",
        "description": "JSON Schema for hyperfart --export-json schema version 2 output.",
        "mimeType": "application/json",
        "size": len(EXPORT_SCHEMA_TEXT.encode("utf-8")),
    },
    {
        "uri": PLOT_SCHEMA_URI,
        "name": "plot-summary-schema-v1",
        "title": "Plot summary JSON schema version 1",
        "description": "JSON Schema for hyperfart-plot --summary-json schema hyperfart-plot-summary/v1 output.",
        "mimeType": "application/json",
        "size": len(PLOT_SCHEMA_TEXT.encode("utf-8")),
    },
    {
        "uri": BENCHMARK_SCHEMA_URI,
        "name": "mcp-benchmark-result-schema-v1",
        "title": "MCP benchmark result schema version 1",
        "description": "JSON Schema for hyperfart-mcp benchmark tool structuredContent output.",
        "mimeType": "application/json",
        "size": len(BENCHMARK_SCHEMA_TEXT.encode("utf-8")),
    },
]
EXPECTED_DOCUMENTS = {
    EXPORT_SCHEMA_URI: EXPORT_SCHEMA_TEXT,
    PLOT_SCHEMA_URI: PLOT_SCHEMA_TEXT,
    BENCHMARK_SCHEMA_URI: BENCHMARK_SCHEMA_TEXT,
}
EXPORT_SCHEMA = json.loads(EXPORT_SCHEMA_TEXT)
PLOT_SCHEMA = json.loads(PLOT_SCHEMA_TEXT)
BENCHMARK_SCHEMA = json.loads(BENCHMARK_SCHEMA_TEXT)
TOOL_ERROR_CODES = {
    "invalid_arguments",
    "input_unavailable",
    "input_too_large",
    "invalid_input_schema",
    "incompatible_inputs",
    "benchmark_busy",
    "benchmark_timeout",
    "benchmark_failed",
}
MISSING = object()


def json_equal(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if isinstance(left, dict) and isinstance(right, dict):
        return set(left) == set(right) and all(
            json_equal(left[key], right[key]) for key in left
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            json_equal(a, b) for a, b in zip(left, right)
        )
    return type(left) is type(right) and left == right


def schema_type_matches(instance, type_name):
    if type_name == "object":
        return isinstance(instance, dict)
    if type_name == "array":
        return isinstance(instance, list)
    if type_name == "string":
        return isinstance(instance, str)
    if type_name == "number":
        return isinstance(instance, (int, float)) and not isinstance(instance, bool)
    if type_name == "integer":
        if isinstance(instance, bool):
            return False
        if isinstance(instance, int):
            return True
        return isinstance(instance, float) and instance.is_integer()
    if type_name == "boolean":
        return isinstance(instance, bool)
    if type_name == "null":
        return instance is None
    return False


def resolve_schema_ref(ref, root):
    assert ref.startswith("#/"), ref
    node = root
    for segment in ref[2:].split("/"):
        segment = segment.replace("~1", "/").replace("~0", "~")
        node = node[segment]
    return node


def validate_schema(instance, schema, root=None):
    if root is None:
        root = schema
    if "$ref" in schema:
        return validate_schema(instance, resolve_schema_ref(schema["$ref"], root), root)
    errors = []
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(schema_type_matches(instance, name) for name in types):
            errors.append(f"type {types!r} does not match {type(instance).__name__}")
            return errors
    if "const" in schema and not json_equal(instance, schema["const"]):
        errors.append(f"const {schema['const']!r} does not match {instance!r}")
    if "enum" in schema and not any(json_equal(instance, value) for value in schema["enum"]):
        errors.append(f"enum {schema['enum']!r} does not match {instance!r}")
    if "oneOf" in schema:
        matches = 0
        for branch in schema["oneOf"]:
            if not validate_schema(instance, branch, root):
                matches += 1
        if matches != 1:
            errors.append(f"oneOf matched {matches} branches")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"missing required property {key!r}")
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                errors.extend(
                    f"{key}: {message}"
                    for message in validate_schema(value, properties[key], root)
                )
            else:
                additional = schema.get("additionalProperties", True)
                if additional is False:
                    errors.append(f"unexpected property {key!r}")
                elif isinstance(additional, dict):
                    errors.extend(
                        f"{key}: {message}"
                        for message in validate_schema(value, additional, root)
                    )
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append("too few items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append("too many items")
        if "items" in schema:
            for index, item in enumerate(instance):
                errors.extend(
                    f"[{index}]: {message}"
                    for message in validate_schema(item, schema["items"], root)
                )
    if isinstance(instance, str) and "minLength" in schema:
        if len(instance) < schema["minLength"]:
            errors.append("string shorter than minLength")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append("number below minimum")
    return errors


def resolve_binary(argument):
    candidate = Path(argument)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / candidate).resolve()


def request_line(method, params=None, request_id=1, meta=None):
    if params is None:
        params = {}
    if meta is not None:
        params = dict(params)
        params["_meta"] = meta
    return json.dumps(
        {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params},
        separators=(",", ":"),
    )


class Server:
    def __init__(self, binary, env=None):
        if env is None:
            env = {"PATH": "/nonexistent"}
        self.process = subprocess.Popen(
            [str(binary)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )

    def send_raw(self, text):
        self.process.stdin.write(text)
        self.process.stdin.flush()

    def send_line(self, line):
        self.send_raw(line + "\n")

    def read_line(self):
        ready, _, _ = select.select([self.process.stdout], [], [], 5.0)
        assert ready, "server produced no response within 5 seconds"
        line = self.process.stdout.readline()
        assert line != "", "server closed stdout before responding"
        return line.rstrip("\n")

    def request(self, method, params=None, request_id=1, meta=None):
        self.send_line(request_line(method, params, request_id, meta))
        response = json.loads(self.read_line())
        assert response.get("jsonrpc") == "2.0", response
        return response

    def request_raw(self, method, params=None, request_id=1, meta=None):
        self.send_line(request_line(method, params, request_id, meta))
        return self.read_line()

    def close(self):
        if self.process.stdin and not self.process.stdin.closed:
            self.process.stdin.close()
        stdout_rest = self.process.stdout.read()
        stderr = self.process.stderr.read()
        returncode = self.process.wait(timeout=5)
        return stdout_rest, stderr, returncode

    def terminate(self):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=5)


def resolve_plot_binary(binary):
    candidate = binary.parent / "hyperfart-plot"
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / "bin" / "hyperfart-plot").resolve()


def call_tool(server, name, arguments=MISSING, request_id="tool"):
    params = {"name": name}
    if arguments is not MISSING:
        params["arguments"] = arguments
    return server.request("tools/call", params, request_id=request_id, meta=META)


def assert_artifact_result(result, label):
    assert result["resultType"] == "complete", (label, result)
    assert result["isError"] is False, (label, result)
    assert set(result) == {"content", "structuredContent", "isError", "resultType"}, (label, result)
    structured = result["structuredContent"]
    errors = validate_schema(structured, PLOT_SCHEMA)
    assert not errors, (label, errors)
    content = result["content"]
    assert isinstance(content, list) and len(content) == 1, (label, content)
    block = content[0]
    assert set(block) == {"type", "resource"}, (label, block)
    assert block["type"] == "resource", (label, block)
    resource = block["resource"]
    assert set(resource) == {"uri", "mimeType", "text"}, (label, resource)
    assert resource["mimeType"] == "application/json", (label, resource)
    assert isinstance(resource["uri"], str) and resource["uri"], (label, resource)
    artifact = json.loads(resource["text"])
    assert artifact == structured, (label, "resource text differs from structuredContent")
    errors = validate_schema(artifact, PLOT_SCHEMA)
    assert not errors, (label, errors)
    assert len(resource["text"].encode("utf-8")) > 0, (label, resource)
    return resource


def assert_tool_error(result, expected_code, substrings=(), label=""):
    assert result["resultType"] == "complete", (label, result)
    assert result["isError"] is True, (label, result)
    assert set(result) == {"content", "structuredContent", "isError", "resultType"}, (label, result)
    structured = result["structuredContent"]
    assert isinstance(structured, dict) and set(structured) == {"error"}, (label, structured)
    error = structured["error"]
    assert set(error) == {"code", "message"}, (label, error)
    assert error["code"] == expected_code, (label, error)
    assert error["code"] in TOOL_ERROR_CODES, (label, error)
    assert isinstance(error["message"], str) and error["message"], (label, error)
    for substring in substrings:
        assert substring in error["message"], (label, substring, error["message"])
    content = result["content"]
    assert isinstance(content, list) and len(content) == 1, (label, content)
    block = content[0]
    assert set(block) == {"type", "text"}, (label, block)
    assert block["type"] == "text", (label, block)
    assert json.loads(block["text"]) == structured, (label, block)
    assert block["text"] == json.dumps(structured, separators=(",", ":"), ensure_ascii=False), (
        label,
        block,
    )


def percent_encode(text):
    return quote(text, safe="-._~")


def write_export(path, document):
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def export_document(primary_metric, commands, version_key="hyperfart_version", version_value="0.1.0"):
    results = []
    for spec in commands:
        samples = spec["samples"]
        sample_count = len(next(iter(samples.values())))
        measurements = []
        for index in range(sample_count):
            measurement = {}
            for metric, values in samples.items():
                unit = "second" if metric.startswith("time_") else "byte"
                measurement[metric] = {"value": values[index], "unit": unit}
            measurement["exit_code"] = {"value": 0}
            measurements.append(measurement)
        result = {
            "command": spec["command"],
            "measurements": measurements,
            "summary": {},
        }
        if "name" in spec:
            result["name"] = spec["name"]
        results.append(result)
    return {
        "schema_version": 2,
        "metadata": {
            version_key: version_value,
            "start_time": "2026-01-01T00:00:00Z",
            "platform": {"os": "linux", "architecture": "x86_64"},
        },
        "primary_metric": primary_metric,
        "results": results,
    }


def base_commands():
    return [
        {
            "command": "sleep 0.01",
            "name": "alpha benchmark",
            "samples": {
                "time_wall_clock": [0.010, 0.012, 0.011, 0.013],
                "time_cpu": [0.004, 0.005, 0.0045, 0.0055],
                "memory_peak_resident": [1048576, 1049600, 1049088, 1049344],
            },
        },
        {
            "command": "sleep 0.02",
            "samples": {
                "time_wall_clock": [0.020, 0.023, 0.019, 0.022],
                "time_cpu": [0.008, 0.009, 0.0085, 0.0095],
                "memory_peak_resident": [2097152, 2098176, 2097664, 2097920],
            },
        },
    ]


def second_commands():
    commands = base_commands()
    commands[0]["samples"] = {
        "time_wall_clock": [0.011, 0.013, 0.012, 0.014],
        "time_cpu": [0.0045, 0.0055, 0.005, 0.006],
        "memory_peak_resident": [1049600, 1050624, 1050112, 1050368],
    }
    commands[1]["samples"] = {
        "time_wall_clock": [0.021, 0.024, 0.020, 0.023],
        "time_cpu": [0.0085, 0.0095, 0.009, 0.010],
        "memory_peak_resident": [2098176, 2099200, 2098688, 2098944],
    }
    return commands


def plot_summary(plot_binary, output_path, files, metric=None, comparison=False):
    args = [str(plot_binary), "--summary-json", str(output_path)]
    if comparison:
        args.append("--comparison")
    if metric is not None:
        args.extend(["--metric", metric])
    args.extend(str(path) for path in files)
    result = subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    assert result.returncode == 0, (args, result.returncode, result.stderr)
    return json.loads(output_path.read_text(encoding="utf-8"))


def check_cli(binary):
    result = subprocess.run(
        [str(binary), "--version"],
        capture_output=True,
        text=True,
        env={"PATH": "/nonexistent"},
        timeout=10,
    )
    assert result.returncode == 0, result.returncode
    assert result.stdout == EXPECTED_VERSION, result.stdout
    assert result.stderr == "", result.stderr
    assert result.stdout == "hyperfart-mcp 0.1.0\n"

    result = subprocess.run(
        [str(binary), "--help"],
        capture_output=True,
        text=True,
        env={"PATH": "/nonexistent"},
        timeout=10,
    )
    assert result.returncode == 0, result.returncode
    assert result.stdout.startswith("Usage: hyperfart-mcp "), result.stdout
    for token in ("metric", "summarize", "compare", "benchmark", "schema"):
        assert token in result.stdout, (token, result.stdout)
    assert result.stderr == "", result.stderr

    result = subprocess.run(
        [str(binary), "--bogus"],
        capture_output=True,
        text=True,
        env={"PATH": "/nonexistent"},
        timeout=10,
    )
    assert result.returncode == 2, result.returncode
    assert result.stdout == "", result.stdout
    assert "error:" in result.stderr and "Usage: hyperfart-mcp " in result.stderr, result.stderr
    print("ok: --version, --help, and unsupported CLI option exits and streams")


def check_discover_and_metadata(server):
    response = server.request("server/discover", meta=META, request_id=1)
    result = response["result"]
    assert response["id"] == 1, response
    assert result["supportedVersions"] == [PROTOCOL_VERSION], result
    assert result["capabilities"] == {"tools": {}, "resources": {}}, result
    assert result["resultType"] == "complete", result
    assert isinstance(result["instructions"], str), result
    assert result["_meta"]["io.modelcontextprotocol/serverInfo"] == {
        "name": "hyperfart-mcp",
        "version": "0.1.0",
    }, result

    response = server.request("initialize", {"protocolVersion": "2025-11-25"}, request_id=2)
    error = response["error"]
    assert error["code"] == -32022, error
    assert error["data"] == {
        "supported": [PROTOCOL_VERSION],
        "requested": "2025-11-25",
    }, error
    assert response["id"] == 2, response

    response = server.request("initialize", request_id=3)
    error = response["error"]
    assert error["code"] == -32022, error
    assert error["data"] == {"supported": [PROTOCOL_VERSION]}, error
    assert "requested" not in error["data"]

    response = server.request(
        "tools/list",
        request_id=4,
        meta={**META, "io.modelcontextprotocol/protocolVersion": "2025-11-25"},
    )
    error = response["error"]
    assert error["code"] == -32022, error
    assert error["data"] == {
        "supported": [PROTOCOL_VERSION],
        "requested": "2025-11-25",
    }, error

    missing_version = {
        "io.modelcontextprotocol/clientInfo": CLIENT_INFO,
        "io.modelcontextprotocol/clientCapabilities": {},
    }
    response = server.request("tools/list", request_id=5, meta=missing_version)
    assert response["error"]["code"] == -32022, response
    assert response["error"]["data"] == {"supported": [PROTOCOL_VERSION]}, response

    response = server.request(
        "tools/list",
        request_id=6,
        meta={**META, "io.modelcontextprotocol/protocolVersion": 20260728},
    )
    assert response["error"]["code"] == -32602, response

    response = server.request("tools/list", request_id=7, meta=META)
    assert "result" in response, response
    server.send_line(
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/list",
                "params": {"_meta": META},
            },
            separators=(",", ":"),
        )
    )
    assert json.loads(server.read_line())["id"] == 8

    server.send_line(
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/list",
                "params": "invalid",
            },
            separators=(",", ":"),
        )
    )
    response = json.loads(server.read_line())
    assert response["error"]["code"] == -32602, response

    server.send_line(
        json.dumps(
            {"jsonrpc": "2.0", "id": 10, "method": "tools/list"},
            separators=(",", ":"),
        )
    )
    response = json.loads(server.read_line())
    assert response["error"]["code"] == -32602, response

    server.send_line(
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/list",
                "params": {"_meta": {k: v for k, v in META.items() if k != "io.modelcontextprotocol/clientInfo"}},
            },
            separators=(",", ":"),
        )
    )
    response = json.loads(server.read_line())
    assert response["error"]["code"] == -32602, response
    print("ok: server/discover, initialize rejection, and metadata validation")


def check_tools(server):
    response = server.request("tools/list", meta=META, request_id="tools-1")
    assert response["id"] == "tools-1", response
    result = response["result"]
    assert result["resultType"] == "complete", result
    assert "nextCursor" not in result, result
    tools = result["tools"]
    assert len(tools) == 4, tools
    assert [item["name"] for item in tools] == [
        "list_metrics",
        "summarize",
        "compare",
        "benchmark",
    ], tools
    tool = tools[0]
    assert tool["name"] == "list_metrics", tool
    assert isinstance(tool.get("title"), str), tool
    assert isinstance(tool.get("description"), str), tool
    assert tool["inputSchema"] == {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    }, tool["inputSchema"]
    assert "required" not in tool["inputSchema"]
    output_schema = tool["outputSchema"]
    assert output_schema["type"] == "object", output_schema
    assert output_schema["required"] == ["metrics"], output_schema
    metrics_schema = output_schema["properties"]["metrics"]
    assert metrics_schema["type"] == "array", metrics_schema
    item = metrics_schema["items"]
    assert item["type"] == "object", item
    assert set(item["required"]) == {"name", "label", "unit", "kind"}, item
    assert item["properties"]["kind"]["enum"] == ["time", "memory", "counter"], item
    assert tool["annotations"] == {
        "title": "List metrics",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }, tool["annotations"]

    response = server.request(
        "tools/call",
        {"name": "list_metrics"},
        request_id=42,
        meta=META,
    )
    assert response["id"] == 42, response
    result = response["result"]
    assert result["resultType"] == "complete", result
    assert result["isError"] is False, result
    assert result["structuredContent"] == {"metrics": EXPECTED_METRICS}, result
    assert result["content"] == [
        {
            "type": "text",
            "text": json.dumps({"metrics": EXPECTED_METRICS}, separators=(",", ":")),
        }
    ], result["content"]

    response = server.request(
        "tools/call",
        {"name": "list_metrics", "arguments": {"unexpected": 1}},
        request_id="bad-args",
        meta=META,
    )
    assert response["id"] == "bad-args", response
    result = response["result"]
    assert result["resultType"] == "complete", result
    assert result["isError"] is True, result
    error = result["structuredContent"]["error"]
    assert error["code"] == "invalid_arguments", error
    assert isinstance(error["message"], str) and "unexpected" in error["message"], error
    assert result["content"][0]["type"] == "text", result
    assert json.loads(result["content"][0]["text"]) == result["structuredContent"]

    response = server.request(
        "tools/call",
        {"name": "unknown_tool"},
        request_id=43,
        meta=META,
    )
    assert response["error"]["code"] == -32602, response
    response = server.request(
        "tools/call",
        {"name": "list_metrics", "arguments": []},
        request_id=44,
        meta=META,
    )
    assert response["error"]["code"] == -32602, response
    response = server.request("tools/call", {}, request_id=45, meta=META)
    assert response["error"]["code"] == -32602, response
    print("ok: tools/list, list_metrics call, invalid arguments, and tool errors")


def check_resources(server):
    response = server.request("resources/list", meta=META, request_id=20)
    result = response["result"]
    assert result["resultType"] == "complete", result
    assert "nextCursor" not in result, result
    assert result["resources"] == EXPECTED_RESOURCES, result["resources"]

    response = server.request("resources/templates/list", meta=META, request_id=21)
    assert response["result"] == {
        "resourceTemplates": [],
        "resultType": "complete",
    }, response

    for index, resource in enumerate(EXPECTED_RESOURCES, start=22):
        response = server.request(
            "resources/read",
            {"uri": resource["uri"]},
            request_id=index,
            meta=META,
        )
        result = response["result"]
        assert result["resultType"] == "complete", result
        assert result["contents"] == [
            {
                "uri": resource["uri"],
                "mimeType": "application/json",
                "text": EXPECTED_DOCUMENTS[resource["uri"]],
            }
        ], result
        assert len(result["contents"][0]["text"].encode("utf-8")) == resource["size"]

    response = server.request(
        "resources/read",
        {"uri": "hyperfart://schema/unknown/v1"},
        request_id=30,
        meta=META,
    )
    assert response["error"]["code"] == -32602, response
    response = server.request("resources/read", {}, request_id=31, meta=META)
    assert response["error"]["code"] == -32602, response
    response = server.request(
        "resources/read",
        {"uri": 7},
        request_id=32,
        meta=META,
    )
    assert response["error"]["code"] == -32602, response
    print("ok: resources/list, empty templates, exact schema reads, and unknown URI rejection")


def check_framing_and_errors(server):
    server.send_raw("\n\r\n   \n")
    server.send_line(request_line("server/discover", meta=META, request_id=50) + "\r")
    response = json.loads(server.read_line())
    assert response["id"] == 50 and "result" in response, response

    server.send_line("{")
    response = json.loads(server.read_line())
    assert response["error"]["code"] == -32700, response
    assert response["id"] is None, response

    batch = json.dumps(
        [{"jsonrpc": "2.0", "id": 51, "method": "server/discover", "params": {"_meta": META}}],
        separators=(",", ":"),
    )
    server.send_line(batch)
    response = json.loads(server.read_line())
    assert response["error"]["code"] == -32600, response
    assert response["id"] is None, response

    server.send_line(json.dumps({"jsonrpc": "1.0", "id": 52, "method": "server/discover"}))
    response = json.loads(server.read_line())
    assert response["error"]["code"] == -32600, response

    server.send_line(
        json.dumps({"jsonrpc": "2.0", "id": 53, "method": "ping", "params": {"_meta": META}})
    )
    response = json.loads(server.read_line())
    assert response["error"]["code"] == -32601, response
    assert response["id"] == 53, response

    server.send_line(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}))
    response = json.loads(server.read_line())
    assert response["error"]["code"] == -32601, response
    assert response["id"] is None, response

    for method in ("prompts/list", "subscriptions/listen", "unknown/method"):
        server.send_line(
            json.dumps({"jsonrpc": "2.0", "id": 54, "method": method, "params": {"_meta": META}})
        )
        response = json.loads(server.read_line())
        assert response["error"]["code"] == -32601, response
    print("ok: framing, blank lines, CR stripping, parse/invalid/unknown errors")


def eof_request_of_length(request_id, length):
    line = request_line("server/discover", meta=META, request_id=request_id)
    assert len(line) <= length, (len(line), length)
    return line + " " * (length - len(line))


def check_eof_final_records(binary):
    short_line = request_line("server/discover", meta=META, request_id="eof-short")
    assert len(short_line) < 4096, len(short_line)
    cases = (
        ("short", short_line, "eof-short"),
        ("4096", eof_request_of_length("eof-4096", 4096), "eof-4096"),
        ("long", eof_request_of_length("eof-long", 5000), "eof-long"),
    )
    for label, payload, request_id in cases:
        assert "\n" not in payload, label
        result = subprocess.run(
            [str(binary)],
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={"PATH": "/nonexistent"},
            timeout=10,
        )
        assert result.returncode == 0, (label, result.returncode, result.stderr)
        assert result.stderr == "", (label, result.stderr)
        lines = result.stdout.splitlines()
        assert len(lines) == 1, (label, lines)
        response = json.loads(lines[0])
        assert response["id"] == request_id, (label, response)
        assert response["result"]["supportedVersions"] == [PROTOCOL_VERSION], (label, response)
        assert response["result"]["resultType"] == "complete", (label, response)
    print("ok: EOF processes unterminated final records at short, 4096-byte, and 5000-byte lengths")

    incomplete = '{"jsonrpc":"2.0","id":1,"method":"server/discover"'
    result = subprocess.run(
        [str(binary)],
        input=incomplete,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={"PATH": "/nonexistent"},
        timeout=10,
    )
    assert result.returncode == 0, (result.returncode, result.stderr)
    assert result.stderr == "", result.stderr
    lines = result.stdout.splitlines()
    assert len(lines) == 1, lines
    response = json.loads(lines[0])
    assert response["id"] is None, response
    assert response["error"]["code"] == -32700, response
    print("ok: incomplete JSON at EOF returns -32700 parse error and exits 0")


def expected_plot_input_schema(min_items):
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["files"],
        "properties": {
            "files": {
                "type": "array",
                "minItems": min_items,
                "maxItems": 16,
                "items": {"type": "string", "minLength": 1},
            },
            "metric": {"type": "string", "minLength": 1},
        },
    }


def check_plot_tool_listing(server):
    response = server.request("tools/list", meta=META, request_id="tools-list-plot")
    tools = response["result"]["tools"]
    assert [tool["name"] for tool in tools] == [
        "list_metrics",
        "summarize",
        "compare",
        "benchmark",
    ], tools
    summarize_tool = tools[1]
    compare_tool = tools[2]
    assert summarize_tool["title"] == "Summarize export JSON", summarize_tool
    assert "hyperfart-plot-summary/v1" in summarize_tool["description"], summarize_tool
    assert "comparison" in summarize_tool["description"], summarize_tool
    assert compare_tool["title"] == "Compare export JSON", compare_tool
    assert "hyperfart-plot-summary/v1" in compare_tool["description"], compare_tool
    assert "comparison" in compare_tool["description"], compare_tool
    expected_annotations = {
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
    for tool, min_items in ((summarize_tool, 1), (compare_tool, 2)):
        assert tool["inputSchema"] == expected_plot_input_schema(min_items), tool
        assert tool["annotations"] == expected_annotations, tool
        assert tool["outputSchema"] == PLOT_SCHEMA, tool["name"]
    print("ok: tools/list exposes list_metrics, summarize, compare with schemas and annotations")


def check_plot_tools(server, plot_binary, tmpdir):
    tmp = Path(tmpdir)
    file1 = write_export(tmp / "run-one.json", export_document("time_wall_clock", base_commands()))
    file2 = write_export(
        tmp / "run-two.json",
        export_document(
            "time_wall_clock",
            second_commands(),
            version_key="hyperfine_version",
            version_value="1.19.0",
        ),
    )
    plot_out = tmp / "plot-summary.json"

    response = call_tool(
        server,
        "summarize",
        {"files": [str(file1)]},
        request_id="summarize-one",
    )
    resource = assert_artifact_result(response["result"], "summarize one")
    structured = response["result"]["structuredContent"]
    assert "comparison" not in structured and "parametrized" not in structured, structured
    assert structured == plot_summary(plot_binary, plot_out, [file1]), structured
    assert structured["files"][0]["metric_label"] == "time_wall_clock", structured
    assert structured["files"][0]["version_provider"] == "hyperfart", structured
    assert resource["uri"] == (
        "hyperfart://result/summarize/v1?file=" + percent_encode(str(file1))
    ), resource
    read_response = server.request(
        "resources/read",
        {"uri": resource["uri"]},
        request_id="read-summarize-one",
        meta=META,
    )
    assert read_response["result"] == {
        "contents": [
            {
                "uri": resource["uri"],
                "mimeType": "application/json",
                "text": resource["text"],
            }
        ],
        "resultType": "complete",
    }, read_response

    ordered_files = [file2, file1]
    response = call_tool(
        server,
        "summarize",
        {"files": [str(path) for path in ordered_files]},
        request_id="summarize-two",
    )
    resource = assert_artifact_result(response["result"], "summarize two")
    structured = response["result"]["structuredContent"]
    assert structured == plot_summary(plot_binary, plot_out, ordered_files), structured
    assert [entry["path"] for entry in structured["files"]] == [
        str(file2),
        str(file1),
    ], structured
    assert [entry["version_provider"] for entry in structured["files"]] == [
        "hyperfine",
        "hyperfart",
    ], structured
    assert resource["uri"] == (
        "hyperfart://result/summarize/v1?file="
        + percent_encode(str(file2))
        + "&file="
        + percent_encode(str(file1))
    ), resource

    metric = "memory_peak_resident"
    response = call_tool(
        server,
        "summarize",
        {"files": [str(file1), str(file2)], "metric": metric},
        request_id="summarize-metric",
    )
    resource = assert_artifact_result(response["result"], "summarize metric")
    structured = response["result"]["structuredContent"]
    assert structured == plot_summary(
        plot_binary, plot_out, [file1, file2], metric=metric
    ), structured
    assert all(
        entry["metric"] == metric and entry["metric_label"] == metric
        for entry in structured["files"]
    ), structured
    first_command = structured["files"][0]["commands"][0]
    second_command = structured["files"][0]["commands"][1]
    assert first_command["welch"] is None and first_command["cohens_d"] is None
    assert isinstance(second_command["welch"], dict), second_command
    assert set(second_command["welch"]) == {"t", "df", "p"}, second_command
    assert isinstance(second_command["cohens_d"], (int, float)), second_command
    assert structured["files"][0]["commands"][0]["mean"] > 1024 * 1024 * 0.5, structured
    assert resource["uri"] == (
        "hyperfart://result/summarize/v1?file="
        + percent_encode(str(file1))
        + "&file="
        + percent_encode(str(file2))
        + "&metric="
        + percent_encode(metric)
    ), resource

    response = call_tool(
        server,
        "compare",
        {"files": [str(file1), str(file2)]},
        request_id="compare-two",
    )
    resource = assert_artifact_result(response["result"], "compare two")
    structured = response["result"]["structuredContent"]
    assert structured == plot_summary(
        plot_binary, plot_out, [file1, file2], comparison=True
    ), structured
    assert "comparison" in structured and "parametrized" not in structured, structured
    comparison = structured["comparison"]
    assert comparison["metric"] == "time_wall_clock", comparison
    assert comparison["metric_label"] == "time_wall_clock", comparison
    assert comparison["commands"] == ["alpha benchmark", "sleep 0.02"], comparison
    assert [entry["path"] for entry in comparison["files"]] == [
        str(file1),
        str(file2),
    ], comparison
    assert [entry["label"] for entry in comparison["files"]] == [
        str(file1),
        str(file2),
    ], comparison
    assert all(len(entry["means"]) == 2 for entry in comparison["files"]), comparison
    assert resource["uri"] == (
        "hyperfart://result/compare/v1?file="
        + percent_encode(str(file1))
        + "&file="
        + percent_encode(str(file2))
    ), resource

    response = call_tool(
        server,
        "compare",
        {"files": [str(file1), str(file2)], "metric": metric},
        request_id="compare-metric",
    )
    resource = assert_artifact_result(response["result"], "compare metric")
    structured = response["result"]["structuredContent"]
    assert structured == plot_summary(
        plot_binary, plot_out, [file1, file2], metric=metric, comparison=True
    ), structured
    comparison = structured["comparison"]
    assert comparison["metric"] == metric, comparison
    assert comparison["metric_label"] == metric, comparison
    assert comparison["files"][0]["means"][0] > 1024 * 1024 * 0.5, comparison
    assert resource["uri"] == (
        "hyperfart://result/compare/v1?file="
        + percent_encode(str(file1))
        + "&file="
        + percent_encode(str(file2))
        + "&metric="
        + percent_encode(metric)
    ), resource

    response = server.request("resources/list", meta=META, request_id="resources-after-results")
    assert response["result"]["resources"] == EXPECTED_RESOURCES, response
    response = server.request(
        "resources/templates/list", meta=META, request_id="templates-after-results"
    )
    assert response["result"] == {
        "resourceTemplates": [],
        "resultType": "complete",
    }, response
    print("ok: summarize and compare match hyperfart-plot summary JSON against plot-summary/v1")


def check_plot_tool_errors(server, tmpdir):
    tmp = Path(tmpdir)
    base = write_export(tmp / "error-base.json", export_document("time_wall_clock", base_commands()))
    malformed = tmp / "malformed.json"
    malformed.write_text("{", encoding="utf-8")
    schema_one_document = export_document("time_wall_clock", base_commands())
    schema_one_document["schema_version"] = 1
    schema_one = write_export(tmp / "schema-one.json", schema_one_document)
    missing_metric_document = export_document("time_wall_clock", base_commands())
    for result in missing_metric_document["results"]:
        for measurement in result["measurements"]:
            measurement.pop("time_wall_clock", None)
    missing_metric = write_export(tmp / "missing-metric.json", missing_metric_document)
    cpu_file = write_export(tmp / "error-cpu.json", export_document("time_cpu", base_commands()))
    one_command = write_export(
        tmp / "one-command.json",
        export_document("time_wall_clock", [base_commands()[0]]),
    )
    mismatch_commands = base_commands()
    mismatch_commands[1]["name"] = "different display name"
    mismatch_name = write_export(
        tmp / "mismatch-name.json", export_document("time_wall_clock", mismatch_commands)
    )
    missing_path = tmp / "missing-file.json"
    over_file = tmp / "over-limit.sparse"
    with over_file.open("wb") as handle:
        handle.truncate(8 * 1024 * 1024 + 1)
    total_files = []
    for index in range(3):
        path = tmp / f"total-{index}.sparse"
        with path.open("wb") as handle:
            handle.truncate(6 * 1024 * 1024)
        total_files.append(path)

    def expect(name, arguments, expected_code, substrings, request_id):
        response = call_tool(server, name, arguments, request_id=request_id)
        assert "result" in response, (request_id, response)
        assert_tool_error(
            response["result"],
            expected_code,
            substrings=substrings,
            label=request_id,
        )

    expect("summarize", MISSING, "invalid_arguments", ["files"], "err-missing-args")
    expect(
        "summarize",
        {"metric": "time_wall_clock"},
        "invalid_arguments",
        ["files"],
        "err-missing-files",
    )
    expect("summarize", {"files": []}, "invalid_arguments", ["files"], "err-empty-files")
    expect("compare", {"files": [str(base)]}, "invalid_arguments", ["files"], "err-compare-one")
    expect(
        "summarize",
        {"files": [str(tmp / f"missing-{index}.json") for index in range(17)]},
        "invalid_arguments",
        ["16"],
        "err-too-many-files",
    )
    expect("summarize", {"files": [123]}, "invalid_arguments", ["files[1]"], "err-element-type")
    expect("summarize", {"files": [""]}, "invalid_arguments", ["files[1]"], "err-empty-path")
    expect(
        "summarize",
        {"files": [str(base)], "unexpected": 1},
        "invalid_arguments",
        ["unexpected"],
        "err-unknown-key",
    )
    expect(
        "summarize",
        {"files": [str(base)], "metric": 5},
        "invalid_arguments",
        ["metric"],
        "err-metric-type",
    )
    expect(
        "summarize",
        {"files": [str(base)], "metric": ""},
        "invalid_arguments",
        ["metric"],
        "err-metric-empty",
    )
    print("ok: invalid_arguments tool error shapes and diagnostics")

    expect(
        "summarize",
        {"files": [str(missing_path)]},
        "input_unavailable",
        [str(missing_path)],
        "err-missing-path",
    )
    expect(
        "summarize",
        {"files": [str(over_file)]},
        "input_too_large",
        [str(over_file), "8388608"],
        "err-over-file",
    )
    expect(
        "summarize",
        {"files": [str(path) for path in total_files]},
        "input_too_large",
        [str(total_files[2]), "16777216"],
        "err-over-total",
    )
    print("ok: input_unavailable and input_too_large tool error shapes")

    expect(
        "summarize",
        {"files": [str(malformed)]},
        "invalid_input_schema",
        [str(malformed)],
        "err-malformed-json",
    )
    expect(
        "summarize",
        {"files": [str(schema_one)]},
        "invalid_input_schema",
        [str(schema_one), "schema_version"],
        "err-schema-version",
    )
    expect(
        "summarize",
        {"files": [str(missing_metric)]},
        "invalid_input_schema",
        [str(missing_metric), "time_wall_clock"],
        "err-missing-metric",
    )
    expect(
        "summarize",
        {"files": [str(base)], "metric": "no_such_metric"},
        "invalid_input_schema",
        [str(base), "no_such_metric"],
        "err-selected-metric",
    )
    expect(
        "compare",
        {"files": [str(base), str(cpu_file)]},
        "incompatible_inputs",
        [str(base), str(cpu_file), "different metrics"],
        "err-metric-mismatch",
    )
    expect(
        "compare",
        {"files": [str(base), str(one_command)]},
        "incompatible_inputs",
        [str(one_command), "expected 2"],
        "err-command-count",
    )
    expect(
        "compare",
        {"files": [str(base), str(mismatch_name)]},
        "incompatible_inputs",
        [str(mismatch_name), "command 2"],
        "err-command-name",
    )
    print("ok: invalid_input_schema and incompatible_inputs tool error shapes")


def check_result_uri_behavior(server, tmpdir):
    tmp = Path(tmpdir)
    special_dir = tmp / "café dir & x=1?#%"
    special_dir.mkdir()
    special_file = write_export(
        special_dir / "data 100% ?#&=.json",
        export_document("time_wall_clock", base_commands()),
    )
    response = call_tool(
        server,
        "summarize",
        {"files": [str(special_file)]},
        request_id="special-path",
    )
    resource = assert_artifact_result(response["result"], "special path")
    structured = response["result"]["structuredContent"]
    assert structured["files"][0]["path"] == str(special_file), structured
    expected_uri = "hyperfart://result/summarize/v1?file=" + percent_encode(str(special_file))
    assert resource["uri"] == expected_uri, (resource["uri"], expected_uri)
    for token in ("%2F", "%20", "%26", "%3D", "%3F", "%23", "%25", "%C3%A9"):
        assert token in resource["uri"], (token, resource["uri"])
    read_response = server.request(
        "resources/read",
        {"uri": resource["uri"]},
        request_id="read-special-path",
        meta=META,
    )
    assert read_response["result"]["contents"][0]["text"] == resource["text"], read_response

    base = write_export(tmp / "uri-base.json", export_document("time_wall_clock", base_commands()))
    encoded_base = percent_encode(str(base))
    malformed_uris = [
        ("hyperfart://result/unknown/v1?file=" + encoded_base, "unknown result tool"),
        ("hyperfart://result/summarize/v2?file=" + encoded_base, "version"),
        ("hyperfart://result/summarize/v1?file=%ZZ", "percent escape"),
        ("hyperfart://result/summarize/v1?file=" + encoded_base + "&bogus=1", "unknown query key"),
        (
            "hyperfart://result/summarize/v1?file="
            + encoded_base
            + "&metric=time_wall_clock&metric=time_cpu",
            "duplicate metric",
        ),
        ("hyperfart://result/summarize/v1?metric=time_wall_clock", "missing file"),
        ("hyperfart://result/summarize/v1?file=", "empty file"),
        ("hyperfart://result/compare/v1?file=" + encoded_base, "at least two files"),
        ("hyperfart://result/summarize/v1?file=" + encoded_base + "&metric=", "empty metric"),
        ("hyperfart://result", "prefix"),
    ]
    for index, (uri, reason) in enumerate(malformed_uris):
        response = server.request(
            "resources/read",
            {"uri": uri},
            request_id=f"malformed-result-uri-{index}",
            meta=META,
        )
        assert "error" in response, (uri, response)
        assert response["error"]["code"] == -32602, (uri, response)
        message = response["error"]["message"]
        assert message.startswith("Invalid params:"), (uri, message)
        assert reason in message, (uri, reason, message)

    deleted_file = write_export(tmp / "deleted-input.json", export_document("time_wall_clock", base_commands()))
    response = call_tool(
        server,
        "summarize",
        {"files": [str(deleted_file)]},
        request_id="deleted-input-tool",
    )
    resource = assert_artifact_result(response["result"], "deleted input")
    deleted_file.unlink()
    response = server.request(
        "resources/read",
        {"uri": resource["uri"]},
        request_id="read-deleted-input",
        meta=META,
    )
    assert response["error"]["code"] == -32602, response
    message = response["error"]["message"]
    assert message.startswith("Invalid params:"), message
    assert "input_unavailable" in message and str(deleted_file) in message, message

    invalid_file = tmp / "invalid-recompute.json"
    invalid_file.write_text("{", encoding="utf-8")
    invalid_uri = (
        "hyperfart://result/summarize/v1?file=" + percent_encode(str(invalid_file))
    )
    response = server.request(
        "resources/read",
        {"uri": invalid_uri},
        request_id="read-invalid-recompute",
        meta=META,
    )
    assert response["error"]["code"] == -32602, response
    message = response["error"]["message"]
    assert "invalid_input_schema" in message and str(invalid_file) in message, message

    cpu_file = write_export(tmp / "uri-cpu.json", export_document("time_cpu", base_commands()))
    mismatch_uri = (
        "hyperfart://result/compare/v1?file="
        + encoded_base
        + "&file="
        + percent_encode(str(cpu_file))
    )
    response = server.request(
        "resources/read",
        {"uri": mismatch_uri},
        request_id="read-incompatible-recompute",
        meta=META,
    )
    assert response["error"]["code"] == -32602, response
    assert "incompatible_inputs" in response["error"]["message"], response
    print("ok: result artifact URIs round-trip special paths and reject malformed or failed reads")


def check_determinism(server, tmpdir):
    tmp = Path(tmpdir)
    file1 = write_export(tmp / "det-one.json", export_document("time_wall_clock", base_commands()))
    file2 = write_export(
        tmp / "det-two.json",
        export_document("time_wall_clock", second_commands()),
    )
    summarize_params = {
        "name": "summarize",
        "arguments": {"files": [str(file1), str(file2)]},
    }
    raw_one = server.request_raw(
        "tools/call", summarize_params, request_id="det-summarize", meta=META
    )
    raw_two = server.request_raw(
        "tools/call", summarize_params, request_id="det-summarize", meta=META
    )
    assert raw_one == raw_two, "summarize response bytes differ"
    response = json.loads(raw_one)
    resource = assert_artifact_result(response["result"], "determinism summarize")
    structured = response["result"]["structuredContent"]
    assert [entry["path"] for entry in structured["files"]] == [
        str(file1),
        str(file2),
    ], structured
    assert resource["uri"] == (
        "hyperfart://result/summarize/v1?file="
        + percent_encode(str(file1))
        + "&file="
        + percent_encode(str(file2))
    ), resource

    reversed_response = call_tool(
        server,
        "summarize",
        {"files": [str(file2), str(file1)]},
        request_id="det-summarize-reversed",
    )
    reversed_structured = reversed_response["result"]["structuredContent"]
    assert [entry["path"] for entry in reversed_structured["files"]] == [
        str(file2),
        str(file1),
    ], reversed_structured

    compare_params = {
        "name": "compare",
        "arguments": {"files": [str(file1), str(file2)]},
    }
    raw_one = server.request_raw(
        "tools/call", compare_params, request_id="det-compare", meta=META
    )
    raw_two = server.request_raw(
        "tools/call", compare_params, request_id="det-compare", meta=META
    )
    assert raw_one == raw_two, "compare response bytes differ"
    response = json.loads(raw_one)
    resource = assert_artifact_result(response["result"], "determinism compare")
    structured = response["result"]["structuredContent"]
    comparison = structured["comparison"]
    assert [entry["path"] for entry in comparison["files"]] == [
        str(file1),
        str(file2),
    ], comparison
    assert resource["uri"] == (
        "hyperfart://result/compare/v1?file="
        + percent_encode(str(file1))
        + "&file="
        + percent_encode(str(file2))
    ), resource

    reversed_response = call_tool(
        server,
        "compare",
        {"files": [str(file2), str(file1)]},
        request_id="det-compare-reversed",
    )
    reversed_comparison = reversed_response["result"]["structuredContent"]["comparison"]
    assert [entry["path"] for entry in reversed_comparison["files"]] == [
        str(file2),
        str(file1),
    ], reversed_comparison
    print("ok: summarize and compare responses and result URIs are deterministic and ordered")


def benchmark_env(tmpdir):
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "TMPDIR": str(tmpdir),
    }


def expected_benchmark_input_schema():
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["command", "runs"],
        "properties": {
            "command": {"type": "string", "minLength": 1, "maxLength": 4096},
            "runs": {"type": "integer", "minimum": 1, "maximum": 1000},
            "warmup": {"type": "integer", "minimum": 0, "maximum": 1000},
            "timeoutSeconds": {"type": "integer", "minimum": 1, "maximum": 60},
            "shell": {"type": "string", "minLength": 1, "maxLength": 2048},
            "env": {"type": "string", "minLength": 1, "maxLength": 4096},
            "metrics": {"type": "string", "minLength": 1, "maxLength": 1024},
            "parameters": {
                "type": "array",
                "minItems": 1,
                "maxItems": 4,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["name"],
                    "properties": {
                        "name": {"type": "string", "minLength": 1, "maxLength": 64},
                        "values": {
                            "type": "array",
                            "minItems": 1,
                            "maxItems": 100,
                            "items": {"type": "string", "minLength": 1, "maxLength": 256}
                        },
                        "min": {"type": "string", "minLength": 1, "maxLength": 64},
                        "max": {"type": "string", "minLength": 1, "maxLength": 64},
                        "step": {"type": "string", "minLength": 1, "maxLength": 64}
                    }
                }
            },
            "ignoreFailure": {"type": "string", "minLength": 1, "maxLength": 256},
            "commandName": {"type": "string", "minLength": 1, "maxLength": 1024},
            "prepare": {"type": "string", "minLength": 1, "maxLength": 2048},
            "setup": {"type": "string", "minLength": 1, "maxLength": 2048},
            "conclude": {"type": "string", "minLength": 1, "maxLength": 2048},
            "cleanup": {"type": "string", "minLength": 1, "maxLength": 2048},
        },
    }


def assert_benchmark_result(
    result,
    command,
    runs,
    warmup,
    timeout_seconds,
    lifecycle=None,
    shell=None,
    env=None,
    metrics=None,
    parameters=None,
    ignore_failure=None,
    command_name=None,
    result_count=1,
    primary_metric="time_wall_clock",
    label="",
):
    assert result["resultType"] == "complete", (label, result)
    assert result["isError"] is False, (label, result)
    assert set(result) == {"content", "structuredContent", "isError", "resultType"}, (
        label,
        result,
    )
    structured = result["structuredContent"]
    errors = validate_schema(structured, BENCHMARK_SCHEMA)
    assert not errors, (label, errors)
    metadata = structured["metadata"]
    assert metadata["command"] == command, (label, metadata)
    assert metadata["runs"] == runs, (label, metadata)
    assert metadata["warmup"] == warmup, (label, metadata)
    assert metadata["timeoutSeconds"] == timeout_seconds, (label, metadata)
    elapsed = metadata["elapsedSeconds"]
    assert isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool), (
        label,
        metadata,
    )
    assert math.isfinite(elapsed) and elapsed >= 0, (label, metadata)
    optional = [
        name
        for name in ("prepare", "setup", "conclude", "cleanup")
        if lifecycle is not None and name in lifecycle
    ]
    passthrough = {}
    if shell is not None:
        passthrough["shell"] = shell
    if env is not None:
        passthrough["env"] = env
    if metrics is not None:
        passthrough["metrics"] = metrics
    if parameters is not None:
        passthrough["parameters"] = parameters
    if ignore_failure is not None:
        passthrough["ignoreFailure"] = ignore_failure
    if command_name is not None:
        passthrough["commandName"] = command_name
    expected_keys = {
        "command",
        "runs",
        "warmup",
        "timeoutSeconds",
        "elapsedSeconds",
        "hostLoad",
    } | set(optional) | set(passthrough)
    assert set(metadata) == expected_keys, (label, metadata)
    for name in optional:
        assert metadata[name] == lifecycle[name], (label, name, metadata)
    for name, value in passthrough.items():
        assert metadata[name] == value, (label, name, metadata)
    host_load = metadata["hostLoad"]
    assert set(host_load) == {"source", "before", "after"}, (label, host_load)
    if sys.platform.startswith("linux") and Path("/proc/loadavg").exists():
        assert host_load["source"] == "/proc/loadavg", (label, host_load)
        for key in ("before", "after"):
            sample = host_load[key]
            assert isinstance(sample, dict), (label, key, sample)
            assert set(sample) == {
                "load1",
                "load5",
                "load15",
                "running",
                "total",
                "lastPid",
            }, (label, key, sample)
            for name in ("load1", "load5", "load15"):
                value = sample[name]
                assert isinstance(value, (int, float)) and not isinstance(
                    value, bool
                ), (label, key, name, value)
                assert math.isfinite(value), (label, key, name, value)
            for name in ("running", "total", "lastPid"):
                value = sample[name]
                assert isinstance(value, int) and not isinstance(value, bool), (
                    label,
                    key,
                    name,
                    value,
                )
                assert value >= 0, (label, key, name, value)
    else:
        assert host_load["source"] in ("/proc/loadavg", None), (label, host_load)
    content = result["content"]
    assert isinstance(content, list) and len(content) == 2, (label, content)
    metadata_block, resource_block = content
    assert set(metadata_block) == {"type", "text"}, (label, metadata_block)
    assert metadata_block["type"] == "text", (label, metadata_block)
    assert json.loads(metadata_block["text"]) == metadata, (label, metadata_block)
    assert set(resource_block) == {"type", "resource"}, (label, resource_block)
    assert resource_block["type"] == "resource", (label, resource_block)
    resource = resource_block["resource"]
    assert set(resource) == {"uri", "mimeType", "text"}, (label, resource)
    assert resource["uri"] == BENCHMARK_RESULT_URI, (label, resource)
    assert resource["mimeType"] == "application/json", (label, resource)
    artifact = json.loads(resource["text"])
    assert artifact == structured["export"], (label, "resource differ")
    errors = validate_schema(structured["export"], EXPORT_SCHEMA)
    assert not errors, (label, errors)
    errors = validate_schema(artifact, EXPORT_SCHEMA)
    assert not errors, (label, errors)
    assert artifact["schema_version"] == 2, (label, artifact)
    assert artifact["primary_metric"] == primary_metric, (label, artifact)
    assert len(artifact["results"]) == result_count, (label, artifact)
    for entry in artifact["results"]:
        assert len(entry["measurements"]) == runs, (label, artifact)
    return resource


def check_benchmark_listing(server):
    response = server.request("tools/list", meta=META, request_id="tools-list-benchmark")
    tools = response["result"]["tools"]
    assert [tool["name"] for tool in tools] == [
        "list_metrics",
        "summarize",
        "compare",
        "benchmark",
    ], tools
    tool = tools[3]
    assert tool["title"] == "Benchmark command", tool
    assert tool["inputSchema"] == expected_benchmark_input_schema(), tool
    assert tool["outputSchema"] == BENCHMARK_SCHEMA, tool
    assert tool["annotations"] == {
        "title": "Benchmark command",
        "readOnlyHint": False,
        "destructiveHint": True,
        "idempotentHint": False,
        "openWorldHint": True,
    }, tool["annotations"]
    description = tool["description"]
    for token in (
        "bin/hyperfart",
        "direct mode",
        "host benchmark mutex",
        "host-load capture",
        "schema-2 export artifact",
        "Lifecycle",
        "sh",
        "direct-mode guard",
        "time_wall_clock",
        "summarize",
        "compare",
        "shell",
        "env",
        "metrics",
        "parameters",
        "ignore-failure",
        "command-name",
    ):
        assert token in description, (token, description)
    print(
        "ok: tools/list exposes list_metrics, summarize, compare, benchmark with schemas and annotations"
    )


def check_benchmark_success(server, tmpdir):
    response = call_tool(
        server,
        "benchmark",
        {"command": "true", "runs": 2},
        request_id="benchmark-success",
    )
    resource = assert_benchmark_result(
        response["result"], "true", 2, 0, 30, label="benchmark success"
    )
    assert resource["uri"] == BENCHMARK_RESULT_URI, resource
    read_response = server.request(
        "resources/read",
        {"uri": BENCHMARK_RESULT_URI},
        request_id="read-benchmark-result",
        meta=META,
    )
    assert "error" in read_response, read_response
    assert read_response["error"]["code"] == -32602, read_response
    message = read_response["error"]["message"]
    assert message.startswith("Invalid params:"), message
    assert "embedded in tool results only" in message, message
    assert "cannot be recomputed statelessly" in message, message
    listed = server.request(
        "resources/list", meta=META, request_id="resources-after-benchmark"
    )["result"]["resources"]
    assert listed == EXPECTED_RESOURCES, listed
    assert all(item["uri"] != BENCHMARK_RESULT_URI for item in listed), listed
    templates = server.request(
        "resources/templates/list", meta=META, request_id="templates-after-benchmark"
    )["result"]
    assert templates == {"resourceTemplates": [], "resultType": "complete"}, templates
    print(
        "ok: benchmark success validates wrapper and export schemas, host load, and embedded-only artifact read"
    )


def check_benchmark_lifecycle_and_failures(server, tmpdir):
    work = Path(tmpdir) / "lifecycle"
    work.mkdir()
    lifecycle = {}
    for name in ("setup", "prepare", "conclude", "cleanup"):
        path = work / f"{name}.txt"
        lifecycle[name] = f"printf {name} > '{path}'"
    response = call_tool(
        server,
        "benchmark",
        {
            "command": "true",
            "runs": 1,
            "warmup": 0,
            "timeoutSeconds": 30,
            **lifecycle,
        },
        request_id="benchmark-lifecycle",
    )
    assert_benchmark_result(
        response["result"],
        "true",
        1,
        0,
        30,
        lifecycle=lifecycle,
        label="benchmark lifecycle",
    )
    for name in lifecycle:
        path = work / f"{name}.txt"
        assert path.exists(), (name, path)
        assert path.read_text(encoding="utf-8") == name, (name, path)
    response = call_tool(
        server,
        "benchmark",
        {"command": "false", "runs": 1},
        request_id="benchmark-fail-command",
    )
    assert_tool_error(
        response["result"],
        "benchmark_failed",
        ["hyperfart exited with status 1", "false"],
        "benchmark fail command",
    )
    response = call_tool(
        server,
        "benchmark",
        {"command": "true && true", "runs": 1},
        request_id="benchmark-shell-syntax",
    )
    assert_tool_error(
        response["result"],
        "benchmark_failed",
        ["contains unquoted shell syntax", "&&"],
        "benchmark shell syntax",
    )
    response = call_tool(
        server,
        "benchmark",
        {"command": "-dash", "runs": 1},
        request_id="benchmark-dash-command",
    )
    assert_tool_error(
        response["result"],
        "benchmark_failed",
        ["-dash", "Failed to run command"],
        "benchmark dash command",
    )
    response = call_tool(
        server,
        "benchmark",
        {"command": "true", "runs": 1, "setup": "false"},
        request_id="benchmark-fail-setup",
    )
    assert_tool_error(
        response["result"],
        "benchmark_failed",
        ["setup", "false"],
        "benchmark fail setup",
    )
    print(
        "ok: benchmark lifecycle option mapping, direct-mode shell guard, -- command handling, and stderr excerpts"
    )


def check_benchmark_passthrough_options(server, tmpdir):
    response = call_tool(
        server,
        "benchmark",
        {"command": "true && true", "runs": 1, "shell": "default"},
        request_id="benchmark-shell-option",
    )
    assert_benchmark_result(
        response["result"],
        "true && true",
        1,
        0,
        30,
        shell="default",
        label="benchmark shell option",
    )
    response = call_tool(
        server,
        "benchmark",
        {"command": "true && true", "runs": 1},
        request_id="benchmark-no-shell-option",
    )
    assert_tool_error(
        response["result"],
        "benchmark_failed",
        ["contains unquoted shell syntax", "&&"],
        "benchmark no shell option",
    )
    env_command = "test \"$HF_MCP_TEST\" = 7"
    response = call_tool(
        server,
        "benchmark",
        {
            "command": env_command,
            "runs": 1,
            "shell": "default",
            "env": "HF_MCP_TEST=7",
        },
        request_id="benchmark-env-option",
    )
    assert_benchmark_result(
        response["result"],
        env_command,
        1,
        0,
        30,
        shell="default",
        env="HF_MCP_TEST=7",
        label="benchmark env option",
    )
    for label, arguments in (
        (
            "benchmark env wrong value",
            {
                "command": env_command,
                "runs": 1,
                "shell": "default",
                "env": "HF_MCP_TEST=8",
            },
        ),
        (
            "benchmark env omitted",
            {"command": env_command, "runs": 1, "shell": "default"},
        ),
    ):
        response = call_tool(
            server,
            "benchmark",
            arguments,
            request_id=label.replace(" ", "-"),
        )
        assert_tool_error(
            response["result"],
            "benchmark_failed",
            ["hyperfart exited with status 1", env_command],
            label,
        )
    response = call_tool(
        server,
        "benchmark",
        {"command": "true", "runs": 1, "metrics": "time_cpu"},
        request_id="benchmark-metrics-option",
    )
    assert_benchmark_result(
        response["result"],
        "true",
        1,
        0,
        30,
        metrics="time_cpu",
        primary_metric="time_cpu",
        label="benchmark metrics option",
    )
    response = call_tool(
        server,
        "benchmark",
        {"command": "true", "runs": 1, "metrics": "bogus"},
        request_id="benchmark-bogus-metrics",
    )
    assert_tool_error(
        response["result"],
        "benchmark_failed",
        ["Unknown metric", "bogus"],
        "benchmark bogus metrics",
    )
    print(
        "ok: benchmark shell, env, and metrics pass through to hyperfart with metadata echoes and primary metric selection"
    )


def check_benchmark_ignore_and_name_options(server, tmpdir):
    response = call_tool(
        server,
        "benchmark",
        {"command": "false", "runs": 1, "ignoreFailure": "all-non-zero"},
        request_id="benchmark-ignore-all-non-zero",
    )
    resource = assert_benchmark_result(
        response["result"],
        "false",
        1,
        0,
        30,
        ignore_failure="all-non-zero",
        label="benchmark ignore all non-zero",
    )
    artifact = json.loads(resource["text"])
    assert artifact["results"][0]["measurements"][0]["exit_code"] == 1, artifact
    assert "Warning: Ignoring non-zero exit code." not in json.dumps(
        response["result"]
    ), response["result"]
    response = call_tool(
        server,
        "benchmark",
        {"command": "false", "runs": 1},
        request_id="benchmark-without-ignore-failure",
    )
    assert_tool_error(
        response["result"],
        "benchmark_failed",
        ["hyperfart exited with status 1", "false"],
        "benchmark without ignore failure",
    )
    response = call_tool(
        server,
        "benchmark",
        {"command": "false", "runs": 1, "ignoreFailure": "1"},
        request_id="benchmark-ignore-exit-1",
    )
    resource = assert_benchmark_result(
        response["result"],
        "false",
        1,
        0,
        30,
        ignore_failure="1",
        label="benchmark ignore exit 1",
    )
    artifact = json.loads(resource["text"])
    assert artifact["results"][0]["measurements"][0]["exit_code"] == 1, artifact
    response = call_tool(
        server,
        "benchmark",
        {"command": "false", "runs": 1, "ignoreFailure": "2"},
        request_id="benchmark-ignore-exit-2",
    )
    assert_tool_error(
        response["result"],
        "benchmark_failed",
        ["hyperfart exited with status 1", "false"],
        "benchmark ignore exit 2",
    )
    response = call_tool(
        server,
        "benchmark",
        {"command": "true", "runs": 1, "commandName": "custom name"},
        request_id="benchmark-command-name",
    )
    resource = assert_benchmark_result(
        response["result"],
        "true",
        1,
        0,
        30,
        command_name="custom name",
        label="benchmark command name",
    )
    artifact = json.loads(resource["text"])
    assert artifact["results"][0]["name"] == "custom name", artifact
    assert artifact["results"][0]["command"] == "true", artifact
    placeholder_parameters = [{"name": "n", "values": ["1", "2"]}]
    response = call_tool(
        server,
        "benchmark",
        {
            "command": "true {n}",
            "runs": 1,
            "parameters": placeholder_parameters,
            "commandName": "custom {n}",
        },
        request_id="benchmark-command-name-placeholder",
    )
    resource = assert_benchmark_result(
        response["result"],
        "true {n}",
        1,
        0,
        30,
        parameters=placeholder_parameters,
        command_name="custom {n}",
        result_count=2,
        label="benchmark command name placeholder",
    )
    artifact = json.loads(resource["text"])
    assert [entry["name"] for entry in artifact["results"]] == [
        "custom 1",
        "custom 2",
    ], artifact
    combined_parameters = [{"name": "n", "values": ["1", "2"]}]
    combined = {
        "command": "true {n}",
        "runs": 1,
        "warmup": 0,
        "timeoutSeconds": 30,
        "shell": "none",
        "env": "HF_MCP_COMBINED={n}",
        "metrics": "time_cpu",
        "parameters": combined_parameters,
        "ignoreFailure": "all-non-zero",
        "commandName": "combined {n}",
        "prepare": "true",
        "setup": "true",
        "conclude": "true",
        "cleanup": "true",
    }
    response = call_tool(
        server,
        "benchmark",
        combined,
        request_id="benchmark-combined-options",
    )
    lifecycle = {
        name: combined[name] for name in ("prepare", "setup", "conclude", "cleanup")
    }
    assert_benchmark_result(
        response["result"],
        "true {n}",
        1,
        0,
        30,
        lifecycle=lifecycle,
        shell="none",
        env="HF_MCP_COMBINED={n}",
        metrics="time_cpu",
        parameters=combined_parameters,
        ignore_failure="all-non-zero",
        command_name="combined {n}",
        result_count=2,
        primary_metric="time_cpu",
        label="benchmark combined options",
    )
    metadata = response["result"]["structuredContent"]["metadata"]
    assert list(metadata) == [
        "command",
        "runs",
        "warmup",
        "timeoutSeconds",
        "shell",
        "env",
        "metrics",
        "parameters",
        "ignoreFailure",
        "commandName",
        "prepare",
        "setup",
        "conclude",
        "cleanup",
        "elapsedSeconds",
        "hostLoad",
    ], list(metadata)
    response = call_tool(
        server,
        "benchmark",
        {"command": "true", "runs": 1, "ignoreFailure": "bogus"},
        request_id="benchmark-ignore-bogus",
    )
    assert_tool_error(
        response["result"],
        "benchmark_failed",
        [
            "hyperfart exited with status 1",
            "Could not read numeric integer argument",
            "ignore-failure",
        ],
        "benchmark ignore bogus",
    )
    print(
        "ok: benchmark ignoreFailure and commandName pass through to hyperfart with metadata echoes, exit codes, and placeholder substitution"
    )


def check_benchmark_argument_validation(server):
    def expect(arguments, substrings, request_id):
        response = call_tool(server, "benchmark", arguments, request_id=request_id)
        assert "result" in response, (request_id, response)
        assert_tool_error(
            response["result"],
            "invalid_arguments",
            substrings,
            label=request_id,
        )

    expect(MISSING, ["command"], "err-benchmark-missing-arguments")
    expect({"runs": 1}, ["command"], "err-benchmark-missing-command")
    expect({"command": "true"}, ["runs"], "err-benchmark-missing-runs")
    expect(
        {"command": "", "runs": 1}, ["command"], "err-benchmark-empty-command"
    )
    expect(
        {"command": "tr\u0000ue", "runs": 1},
        ["command", "NUL"],
        "err-benchmark-nul-command",
    )
    expect(
        {"command": "a" * 4097, "runs": 1},
        ["command", "4096"],
        "err-benchmark-long-command",
    )
    for index, value in enumerate([-1, 0, 1001, True, "1", 1.0]):
        expect(
            {"command": "true", "runs": value},
            ["runs"],
            f"err-benchmark-runs-{index}",
        )
    for field, values in (
        ("warmup", [-1, 1001, True, "0", 1.0]),
        ("timeoutSeconds", [0, 61, True, "30", 30.0]),
    ):
        for index, value in enumerate(values):
            expect(
                {"command": "true", "runs": 1, field: value},
                [field],
                f"err-benchmark-{field}-{index}",
            )
    for name in ("prepare", "setup", "conclude", "cleanup"):
        for index, value in enumerate([1, "", "a" * 2049]):
            expect(
                {"command": "true", "runs": 1, name: value},
                [name],
                f"err-benchmark-{name}-{index}",
            )
    for key in ("unexpected", "style", "output"):
        expect(
            {"command": "true", "runs": 1, key: 1},
            [key],
            f"err-benchmark-unknown-{key}",
        )
    for name, max_len in (
        ("shell", 2048),
        ("env", 4096),
        ("metrics", 1024),
        ("ignoreFailure", 256),
        ("commandName", 1024),
    ):
        for index, value in enumerate((1, "", "a\u0000b", "a" * (max_len + 1))):
            expect(
                {"command": "true", "runs": 1, name: value},
                [name],
                f"err-benchmark-{name}-{index}",
            )
    line = request_line(
        "tools/call",
        {
            "name": "benchmark",
            "arguments": {"command": "true", "runs": 1},
        },
        request_id="err-benchmark-runs-exponent",
        meta=META,
    )
    assert '"runs":1' in line, line
    line = line.replace('"runs":1', '"runs":1e0', 1)
    server.send_line(line)
    response = json.loads(server.read_line())
    assert "result" in response, response
    assert_tool_error(
        response["result"],
        "invalid_arguments",
        ["runs"],
        "err-benchmark-runs-exponent",
    )
    response = call_tool(
        server, "benchmark", [], request_id="err-benchmark-arguments-array"
    )
    assert response["error"]["code"] == -32602, response
    response = call_tool(
        server,
        "benchmark_unknown",
        {"command": "true", "runs": 1},
        request_id="err-benchmark-unknown-tool",
    )
    assert response["error"]["code"] == -32602, response
    print(
        "ok: benchmark argument validation rejects missing, NUL, overlong, non-integer, out-of-range, unknown, and protocol errors"
    )


def check_benchmark_parameters(server, tmpdir):
    list_parameters = [{"name": "n", "values": ["1", "x,y", "z\\w"]}]
    response = call_tool(
        server,
        "benchmark",
        {"command": "true {n}", "runs": 1, "parameters": list_parameters},
        request_id="benchmark-parameters-list",
    )
    resource = assert_benchmark_result(
        response["result"],
        "true {n}",
        1,
        0,
        30,
        parameters=list_parameters,
        result_count=3,
        label="benchmark parameters list",
    )
    artifact = json.loads(resource["text"])
    assert [entry["command"] for entry in artifact["results"]] == [
        "true 1",
        "true x,y",
        "true z\\w",
    ], artifact
    assert [entry["parameters"] for entry in artifact["results"]] == [
        {"n": {"value": value}} for value in ("1", "x,y", "z\\w")
    ], artifact

    pair_parameters = [
        {"name": "a", "values": ["x", "y"]},
        {"name": "b", "values": ["p", "q"]},
    ]
    response = call_tool(
        server,
        "benchmark",
        {"command": "true {a} {b}", "runs": 1, "parameters": pair_parameters},
        request_id="benchmark-parameters-pair",
    )
    resource = assert_benchmark_result(
        response["result"],
        "true {a} {b}",
        1,
        0,
        30,
        parameters=pair_parameters,
        result_count=4,
        label="benchmark parameters pair",
    )
    artifact = json.loads(resource["text"])
    assert [entry["command"] for entry in artifact["results"]] == [
        "true x p",
        "true y p",
        "true x q",
        "true y q",
    ], artifact
    assert [entry["parameters"] for entry in artifact["results"]] == [
        {"a": {"value": a}, "b": {"value": b}}
        for b in ("p", "q")
        for a in ("x", "y")
    ], artifact

    int_parameters = [{"name": "n", "min": "1", "max": "5", "step": "2"}]
    response = call_tool(
        server,
        "benchmark",
        {"command": "true {n}", "runs": 1, "parameters": int_parameters},
        request_id="benchmark-parameters-int-range",
    )
    resource = assert_benchmark_result(
        response["result"],
        "true {n}",
        1,
        0,
        30,
        parameters=int_parameters,
        result_count=3,
        label="benchmark parameters int range",
    )
    artifact = json.loads(resource["text"])
    assert [entry["parameters"]["n"]["value"] for entry in artifact["results"]] == [
        "1",
        "3",
        "5",
    ], artifact

    int_default_parameters = [{"name": "n", "min": "1", "max": "2"}]
    response = call_tool(
        server,
        "benchmark",
        {
            "command": "true {n}",
            "runs": 1,
            "parameters": int_default_parameters,
        },
        request_id="benchmark-parameters-int-default-range",
    )
    resource = assert_benchmark_result(
        response["result"],
        "true {n}",
        1,
        0,
        30,
        parameters=int_default_parameters,
        result_count=2,
        label="benchmark parameters int default range",
    )
    artifact = json.loads(resource["text"])
    assert [entry["parameters"]["n"]["value"] for entry in artifact["results"]] == [
        "1",
        "2",
    ], artifact

    dec_parameters = [{"name": "t", "min": "0.5", "max": "1.5", "step": "0.5"}]
    response = call_tool(
        server,
        "benchmark",
        {"command": "true {t}", "runs": 1, "parameters": dec_parameters},
        request_id="benchmark-parameters-decimal-range",
    )
    resource = assert_benchmark_result(
        response["result"],
        "true {t}",
        1,
        0,
        30,
        parameters=dec_parameters,
        result_count=3,
        label="benchmark parameters decimal range",
    )
    artifact = json.loads(resource["text"])
    assert [entry["parameters"]["t"]["value"] for entry in artifact["results"]] == [
        "0.5",
        "1.0",
        "1.5",
    ], artifact

    env_parameters = [{"name": "threads", "values": ["1", "2"]}]
    env_text = "OMP_NUM_THREADS={threads}"
    response = call_tool(
        server,
        "benchmark",
        {
            "command": "true",
            "runs": 1,
            "env": env_text,
            "parameters": env_parameters,
        },
        request_id="benchmark-parameters-env",
    )
    resource = assert_benchmark_result(
        response["result"],
        "true",
        1,
        0,
        30,
        env=env_text,
        parameters=env_parameters,
        result_count=2,
        label="benchmark parameters env",
    )
    artifact = json.loads(resource["text"])
    assert [entry["environment"] for entry in artifact["results"]] == [
        {"OMP_NUM_THREADS": "1"},
        {"OMP_NUM_THREADS": "2"},
    ], artifact
    assert [entry["name"] for entry in artifact["results"]] == [
        "OMP_NUM_THREADS=1 true",
        "OMP_NUM_THREADS=2 true",
    ], artifact
    print(
        "ok: benchmark parameters pass list, range, Cartesian ordering, list escaping, env substitution, and metadata echo to hyperfart"
    )

    def expect(arguments, substrings, request_id):
        response = call_tool(server, "benchmark", arguments, request_id=request_id)
        assert "result" in response, (request_id, response)
        assert_tool_error(
            response["result"],
            "invalid_arguments",
            substrings,
            label=request_id,
        )

    cases = []
    for label, value in (
        ("int", 1),
        ("string", "x"),
        ("object", {}),
        ("bool", True),
    ):
        cases.append(
            (
                f"not-array-{label}",
                {"command": "true", "runs": 1, "parameters": value},
                ["parameters"],
            )
        )
    cases.extend(
        [
            (
                "empty-array",
                {"command": "true", "runs": 1, "parameters": []},
                ["parameters"],
            ),
            (
                "too-many",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [
                        {"name": f"p{i}", "values": ["1"]} for i in range(5)
                    ],
                },
                ["parameters"],
            ),
            (
                "item-not-object",
                {"command": "true", "runs": 1, "parameters": ["x"]},
                ["parameters[0]"],
            ),
            (
                "item-array",
                {"command": "true", "runs": 1, "parameters": [[]]},
                ["parameters[0]"],
            ),
            (
                "unknown-key",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [
                        {"name": "x", "values": ["1"], "extra": "y"}
                    ],
                },
                ["parameters[0]", "extra"],
            ),
            (
                "missing-name",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"values": ["1"]}],
                },
                ["parameters[0].name"],
            ),
            (
                "name-type",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": 1, "values": ["1"]}],
                },
                ["parameters[0].name"],
            ),
            (
                "name-empty",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "", "values": ["1"]}],
                },
                ["parameters[0].name"],
            ),
            (
                "name-nul",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "a\u0000b", "values": ["1"]}],
                },
                ["parameters[0].name", "NUL"],
            ),
            (
                "name-long",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "a" * 65, "values": ["1"]}],
                },
                ["parameters[0].name", "64"],
            ),
            (
                "duplicate",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [
                        {"name": "x", "values": ["1"]},
                        {"name": "x", "values": ["2"]},
                    ],
                },
                ["parameters[1].name", "duplicates"],
            ),
            (
                "values-type",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": "1"}],
                },
                ["parameters[0].values"],
            ),
            (
                "values-empty",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": []}],
                },
                ["parameters[0].values"],
            ),
            (
                "values-too-many",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": ["1"] * 101}],
                },
                ["parameters[0].values"],
            ),
            (
                "value-type",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": [1]}],
                },
                ["parameters[0].values[0]"],
            ),
            (
                "value-empty",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": [""]}],
                },
                ["parameters[0].values[0]"],
            ),
            (
                "value-nul",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": ["a\u0000b"]}],
                },
                ["parameters[0].values[0]", "NUL"],
            ),
            (
                "value-long",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": ["a" * 257]}],
                },
                ["parameters[0].values[0]", "256"],
            ),
            (
                "values-min",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": ["1"], "min": "1"}],
                },
                ["parameters[0].values", "cannot be combined"],
            ),
            (
                "values-max",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": ["1"], "max": "2"}],
                },
                ["parameters[0].values", "cannot be combined"],
            ),
            (
                "values-step",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "values": ["1"], "step": "1"}],
                },
                ["parameters[0].values", "cannot be combined"],
            ),
            (
                "min-without-max",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "min": "1"}],
                },
                ["parameters[0].min", "requires 'max'"],
            ),
            (
                "max-without-min",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "max": "2"}],
                },
                ["parameters[0].max", "requires 'min'"],
            ),
            (
                "step-alone",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "step": "1"}],
                },
                ["parameters[0].step", "requires both"],
            ),
            (
                "min-step-without-max",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [{"name": "x", "min": "1", "step": "1"}],
                },
                ["parameters[0]"],
            ),
            (
                "only-name",
                {"command": "true", "runs": 1, "parameters": [{"name": "x"}]},
                ["parameters[0]", "requires 'values' or 'min' and 'max'"],
            ),
            (
                "mix",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [
                        {"name": "a", "values": ["1"]},
                        {"name": "b", "min": "1", "max": "2"},
                    ],
                },
                ["parameters", "cannot mix"],
            ),
            (
                "two-ranges",
                {
                    "command": "true",
                    "runs": 1,
                    "parameters": [
                        {"name": "a", "min": "1", "max": "2"},
                        {"name": "b", "min": "1", "max": "2"},
                    ],
                },
                ["parameters", "only one range"],
            ),
        ]
    )
    for field in ("min", "max", "step"):
        for index, value in enumerate([1, "", "a\u0000b", "a" * 65]):
            if field == "min":
                parameter = {"name": "x", "min": value, "max": "2"}
            elif field == "max":
                parameter = {"name": "x", "min": "1", "max": value}
            else:
                parameter = {"name": "x", "min": "1", "max": "2", "step": value}
            cases.append(
                (
                    f"field-{field}-{index}",
                    {"command": "true", "runs": 1, "parameters": [parameter]},
                    [f"parameters[0].{field}"],
                )
            )
    for index, (label, arguments, substrings) in enumerate(cases):
        expect(
            arguments,
            substrings,
            f"err-benchmark-parameters-{index}-{label}",
        )
    print(
        "ok: benchmark parameters validation rejects structural, type, empty, NUL, over-limit, duplicate, conflict, and range/list mixing errors"
    )

    for label, parameters, substrings in (
        (
            "bad-bound",
            [{"name": "n", "min": "abc", "max": "2"}],
            ["hyperfart exited with status 1", "Invalid decimal"],
        ),
        (
            "zero-step",
            [{"name": "n", "min": "1", "max": "5", "step": "0"}],
            ["hyperfart exited with status 1", "Zero is not a valid parameter step"],
        ),
        (
            "empty-range",
            [{"name": "n", "min": "5", "max": "1"}],
            ["hyperfart exited with status 1", "Empty parameter range"],
        ),
    ):
        response = call_tool(
            server,
            "benchmark",
            {"command": "true", "runs": 1, "parameters": parameters},
            request_id=f"benchmark-parameters-{label}",
        )
        assert_tool_error(
            response["result"],
            "benchmark_failed",
            substrings,
            label=f"benchmark parameters {label}",
        )
    print(
        "ok: benchmark parameter rejections return benchmark_failed with hyperfart stderr excerpts"
    )


def check_benchmark_timeout(server, tmpdir):
    work = Path(tmpdir) / "timeout"
    work.mkdir()
    pidfile = work / "child.pid"
    script = work / "spawn-child.sh"
    script.write_text(
        "#!/bin/sh\nsleep 5 &\necho $! > '" + str(pidfile) + "'\nwait\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    start = time.monotonic()
    response = call_tool(
        server,
        "benchmark",
        {
            "command": str(script),
            "runs": 1,
            "warmup": 0,
            "timeoutSeconds": 1,
        },
        request_id="benchmark-timeout",
    )
    elapsed = time.monotonic() - start
    assert_tool_error(
        response["result"],
        "benchmark_timeout",
        ["timed out", "1"],
        "benchmark timeout",
    )
    assert elapsed < 5.0, elapsed
    assert pidfile.exists(), pidfile
    child_pid = int(pidfile.read_text(encoding="utf-8").strip())
    deadline = time.monotonic() + 1.0
    survived = True
    while time.monotonic() < deadline:
        try:
            os.kill(child_pid, 0)
        except ProcessLookupError:
            survived = False
            break
        time.sleep(0.02)
    assert not survived, f"child process {child_pid} survived timeout cleanup"
    response = call_tool(
        server,
        "benchmark",
        {"command": "true", "runs": 1},
        request_id="benchmark-after-timeout",
    )
    assert_benchmark_result(
        response["result"], "true", 1, 0, 30, label="after timeout"
    )
    print(
        "ok: benchmark timeout kills the process group, removes child sleep, and releases the lock"
    )


def check_benchmark_mutex(binary, tmpdir):
    base = Path(tmpdir)
    lock_dir = base / "mutex-lock"
    lock_dir.mkdir()
    work_dir = base / "mutex-work"
    work_dir.mkdir()
    server = Server(binary, env=benchmark_env(lock_dir))
    lock_path = lock_dir / f"hyperfart-mcp-{os.getuid()}-benchmark.lock"
    marker = work_dir / "marker"
    script = work_dir / "marker-script.sh"
    script.write_text(
        f"#!/bin/sh\nprintf ran > '{marker}'\n", encoding="utf-8"
    )
    script.chmod(0o755)

    def assert_lock_is_free():
        fd = os.open(str(lock_path), os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    try:
        lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        start = time.monotonic()
        response = call_tool(
            server,
            "benchmark",
            {"command": str(script), "runs": 1},
            request_id="benchmark-busy",
        )
        busy_elapsed = time.monotonic() - start
        assert_tool_error(
            response["result"],
            "benchmark_busy",
            [str(lock_path)],
            "benchmark busy",
        )
        assert busy_elapsed < 2.0, busy_elapsed
        assert not marker.exists(), "busy benchmark spawned a command"
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)
        assert lock_path.exists()
        response = call_tool(
            server,
            "benchmark",
            {"command": str(script), "runs": 1},
            request_id="benchmark-unlocked-file",
        )
        assert_benchmark_result(
            response["result"],
            str(script),
            1,
            0,
            30,
            label="unlocked lock file",
        )
        assert marker.exists() and marker.read_text(encoding="utf-8") == "ran"
        assert_lock_is_free()
        response = call_tool(
            server,
            "benchmark",
            {"command": "false", "runs": 1},
            request_id="benchmark-fail-lock",
        )
        assert_tool_error(
            response["result"],
            "benchmark_failed",
            ["exited with status"],
            "benchmark fail lock",
        )
        assert_lock_is_free()
        assert lock_path.stat().st_size == 0
        stdout_rest, stderr, returncode = server.close()
        assert stdout_rest == "", stdout_rest
        assert stderr == "", stderr
        assert returncode == 0, returncode
    finally:
        server.terminate()
    print(
        "ok: benchmark mutex reports busy without spawn, accepts unlocked files, and releases after success and failure"
    )


def check_benchmark_missing_sibling(binary, tmpdir):
    work = Path(tmpdir) / "missing-sibling"
    work.mkdir()
    copied = work / "hyperfart-mcp"
    shutil.copy2(binary, copied)
    copied.chmod(0o755)
    server = Server(copied, env={"PATH": "/nonexistent", "TMPDIR": str(work)})
    lock_path = work / f"hyperfart-mcp-{os.getuid()}-benchmark.lock"
    try:
        start = time.monotonic()
        response = call_tool(
            server,
            "benchmark",
            {"command": "true", "runs": 1},
            request_id="benchmark-missing-sibling",
        )
        elapsed = time.monotonic() - start
        assert_tool_error(
            response["result"],
            "benchmark_failed",
            ["hyperfart", str(work / "hyperfart")],
            "benchmark missing sibling",
        )
        assert elapsed < 2.0, elapsed
        assert lock_path.exists(), lock_path
        fd = os.open(str(lock_path), os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
        stdout_rest, stderr, returncode = server.close()
        assert stdout_rest == "", stdout_rest
        assert stderr == "", stderr
        assert returncode == 0, returncode
    finally:
        server.terminate()
    print(
        "ok: benchmark reports a missing sibling executable quickly and releases the lock"
    )


def main(argv):
    binary = resolve_binary(argv[1] if len(argv) > 1 else str(DEFAULT_BINARY))
    check_cli(binary)
    plot_binary = resolve_plot_binary(binary)

    server = Server(binary)
    try:
        check_discover_and_metadata(server)
        check_tools(server)
        check_resources(server)
        check_plot_tool_listing(server)
        with tempfile.TemporaryDirectory() as tmpdir:
            check_plot_tools(server, plot_binary, tmpdir)
            check_plot_tool_errors(server, tmpdir)
            check_result_uri_behavior(server, tmpdir)
            check_determinism(server, tmpdir)
        check_framing_and_errors(server)
        stdout_rest, stderr, returncode = server.close()
        assert stdout_rest == "", stdout_rest
        assert stderr == "", stderr
        assert returncode == 0, returncode
        print("ok: EOF on stdin exits 0 with stdout-only protocol output and empty stderr")
    finally:
        server.terminate()

    check_eof_final_records(binary)
    with tempfile.TemporaryDirectory() as tmpdir:
        bench_server = Server(binary, env=benchmark_env(tmpdir))
        try:
            check_benchmark_listing(bench_server)
            check_benchmark_success(bench_server, tmpdir)
            check_benchmark_lifecycle_and_failures(bench_server, tmpdir)
            check_benchmark_passthrough_options(bench_server, tmpdir)
            check_benchmark_ignore_and_name_options(bench_server, tmpdir)
            check_benchmark_argument_validation(bench_server)
            check_benchmark_parameters(bench_server, tmpdir)
            check_benchmark_timeout(bench_server, tmpdir)
            stdout_rest, stderr, returncode = bench_server.close()
            assert stdout_rest == "", stdout_rest
            assert stderr == "", stderr
            assert returncode == 0, returncode
        finally:
            bench_server.terminate()
        check_benchmark_mutex(binary, tmpdir)
        check_benchmark_missing_sibling(binary, tmpdir)
    print("passed: hyperfart-mcp protocol tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
