"""Shared helpers for the Linux x86_64 bench measurement scripts."""

from __future__ import annotations

import datetime
import hashlib
from pathlib import Path

LOCALE_VARIABLES = (
    "LANG",
    "LC_ALL",
    "LC_NUMERIC",
    "LC_CTYPE",
    "LC_COLLATE",
    "LC_TIME",
    "LC_MONETARY",
    "LC_MESSAGES",
    "LC_PAPER",
    "LC_NAME",
    "LC_ADDRESS",
    "LC_TELEPHONE",
    "LC_MEASUREMENT",
    "LC_IDENTIFICATION",
)


def utc_now() -> str:
    return (
        datetime.datetime.now(datetime.timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_stripped_state(file_output: str) -> str:
    lowered = file_output.lower()
    if "not stripped" in lowered:
        return "not stripped"
    if "stripped" in lowered:
        return "stripped"
    return "unknown"


def locale_snapshot(environment: dict[str, str]) -> dict:
    return {
        name: {"present": name in environment, "value": environment.get(name)}
        for name in LOCALE_VARIABLES
    }


def build_effective_environment(original: dict[str, str]) -> dict[str, str]:
    environment = dict(original)
    environment.pop("LC_ALL", None)
    environment["LC_NUMERIC"] = "C"
    return environment


def order_for_index(index: int) -> list[str]:
    if index % 2 == 0:
        return ["candidate", "reference"]
    return ["reference", "candidate"]


def order_name(order: list[str]) -> str:
    return "candidate_first" if order[0] == "candidate" else "reference_first"
