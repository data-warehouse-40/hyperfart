#!/usr/bin/env python3
"""Stdio protocol checks for the hyperfart-mcp server."""

from __future__ import annotations

import json
import select
import subprocess
import sys
from pathlib import Path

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
]
EXPECTED_DOCUMENTS = {
    EXPORT_SCHEMA_URI: EXPORT_SCHEMA_TEXT,
    PLOT_SCHEMA_URI: PLOT_SCHEMA_TEXT,
}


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
    def __init__(self, binary):
        self.process = subprocess.Popen(
            [str(binary)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={"PATH": "/nonexistent"},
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
    assert len(tools) == 1, tools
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


def main(argv):
    binary = resolve_binary(argv[1] if len(argv) > 1 else str(DEFAULT_BINARY))
    check_cli(binary)

    server = Server(binary)
    try:
        check_discover_and_metadata(server)
        check_tools(server)
        check_resources(server)
        check_framing_and_errors(server)
        stdout_rest, stderr, returncode = server.close()
        assert stdout_rest == "", stdout_rest
        assert stderr == "", stderr
        assert returncode == 0, returncode
        print("ok: EOF on stdin exits 0 with stdout-only protocol output and empty stderr")
    finally:
        server.terminate()

    check_eof_final_records(binary)
    print("passed: hyperfart-mcp protocol tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
