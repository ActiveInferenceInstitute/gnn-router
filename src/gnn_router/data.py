"""JSON, provenance and model records. Model parsing belongs to GNN's reader."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

READER_RELEASE = "6.0.0"
READER_COMMIT = "fe5f9cc0d717e71e3855e0029843da4cc98ef3d4"
# GNN's history was rewritten on 24 December 2026. The retained records name the
# commit that each release tag had before, which holds the same tree.
READER_FORMER_COMMIT = "574a43ed25670d52e1e6c0a8418ab25cb2f47041"


# Source distributions without PEP 610 metadata produced historical v6 corpus records.
# Later profiles must pair a qualified release version with its exact source commit.
# Each qualified CalVer revision has its own record from the installed reader.
CALVER_CANDIDATE_VERSION = "2026.12.12"
CALVER_CANDIDATE_COMMIT = "52872d0d083730a2497264a4e739cd2d80c783ee"
CALVER_ACCEPTED_COMMIT = "2bb42d5b8acc5ccb20709aa83c9f7832933bbfd5"
# GNN's history was rewritten on 24 December 2026. These commits hold the same
# trees as the retained pre-release, accepted, Dec 15, sensing and matrix Core
# main commits. Historical and rewritten pins both remain qualified.
CALVER_CANDIDATE_REWRITTEN_COMMIT = "cc496f92e2c8be4922114fe23be0c4f34aaacc34"
CALVER_REWRITTEN_COMMIT = "20989d4af4b57e8afcce95bf1106c8ccf980c253"
CALVER_DEC15_COMMIT = "65363ceda82a1ee5e048e307bef96078de625829"
CALVER_DEC15_REWRITTEN_COMMIT = "91ef9f80b7ca9f65022571974a7aed2e2d4907dc"
CALVER_SENSING_COMMIT = "7a50479c0f899f95022b224432092f01a789c354"
CALVER_SENSING_REWRITTEN_COMMIT = "4d40f90bd99586929d91a60f6ade7c15916167f4"
CALVER_MATRIX_COMMIT = "736e74491ccecaa41101e4b117582be36122f09c"
CALVER_MATRIX_REWRITTEN_COMMIT = "d009331a0d40cda00bef9354b1beab34da3699d0"
QUALIFIED_READERS = {
    READER_RELEASE: frozenset((None, READER_COMMIT, READER_FORMER_COMMIT)),
    CALVER_CANDIDATE_VERSION: frozenset(
        (
            CALVER_CANDIDATE_COMMIT,
            CALVER_CANDIDATE_REWRITTEN_COMMIT,
            CALVER_ACCEPTED_COMMIT,
            CALVER_REWRITTEN_COMMIT,
            CALVER_DEC15_COMMIT,
            CALVER_DEC15_REWRITTEN_COMMIT,
            CALVER_SENSING_COMMIT,
            CALVER_SENSING_REWRITTEN_COMMIT,
            CALVER_MATRIX_COMMIT,
            CALVER_MATRIX_REWRITTEN_COMMIT,
        )
    ),
}


def check_reader(identity):
    require(isinstance(identity, dict), "model record requires a reader identity")
    release = identity.get("version")
    require(
        isinstance(release, str) and release in QUALIFIED_READERS,
        "model record requires a qualified GNN reader version",
    )
    commit = identity.get("commit")
    require(
        (commit is None or isinstance(commit, str))
        and commit in QUALIFIED_READERS[release],
        "model record reader commit differs from the pin",
    )


class RoutingError(ValueError):
    """Invalid topology, unsafe scientific conversion, or undeliverable batch."""


def require(condition, message):
    if not condition:
        raise RoutingError(message)


def check_object_keys(value):
    """Reject coercion of Python keys before sorting, hashing or reducing."""
    pending = [(value, 0)]
    seen = set()
    while pending:
        item, depth = pending.pop()
        if not isinstance(item, (dict, list, tuple)) or id(item) in seen:
            continue
        require(depth <= 512, "JSON nesting exceeds supported depth")
        # Shared containers need only one check. json.dumps rejects cycles.
        seen.add(id(item))
        if isinstance(item, dict):
            require(
                all(isinstance(key, str) for key in item),
                "JSON objects require string keys",
            )
            pending.extend((child, depth + 1) for child in item.values())
        else:
            pending.extend((child, depth + 1) for child in item)


def canonical(value):
    check_object_keys(value)
    try:
        return json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except ValueError as exc:
        raise RoutingError("payload contains non-finite numbers") from exc
    except RecursionError as exc:
        raise RoutingError("JSON nesting exceeds supported depth") from exc


def digest(value):
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(text):
    def invalid(constant):
        raise RoutingError(f"invalid JSON number: {constant}")

    try:
        value = json.loads(text, parse_constant=invalid, object_pairs_hook=_object)
    except RecursionError as exc:
        raise RoutingError("JSON nesting exceeds supported depth") from exc
    canonical(value)  # also rejects overflowing exponents
    return value


def read_json(path):
    return load_json(Path(path).read_bytes())


def valid_digest(value):
    return isinstance(value, str) and bool(re.fullmatch(r"sha256:[a-f0-9]{64}", value))


READER_DIAGNOSTIC_LIMIT = 512
READER_ERROR_LIMIT = 120


def _clip(text, limit, *, tail=False):
    text = text.strip()
    if len(text) <= limit:
        return text
    return "..." + text[-(limit - 3):] if tail else text[: limit - 3] + "..."


def _error_text(value):
    if isinstance(value, str):
        return value
    try:
        return json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError):
        return str(value)


def _structured_reader_errors(document):
    if not isinstance(document, dict):
        return None
    messages = []
    for gate, accepted in (
        ("parse", "success"),
        ("typecheck", "valid"),
        ("compliance", "valid"),
    ):
        detail = document.get(gate)
        if not isinstance(detail, dict):
            continue
        errors = detail.get("errors")
        if isinstance(errors, list):
            for error in errors[:3]:
                messages.append(
                    f"{gate}: {_clip(_error_text(error), READER_ERROR_LIMIT)}"
                )
        elif isinstance(errors, str) and errors:
            messages.append(f"{gate}: {_clip(errors, READER_ERROR_LIMIT)}")
        if not detail.get(accepted) and not errors:
            messages.append(f"{gate} failed")
    if not messages and "error" in document:
        error = document["error"]
        if isinstance(error, dict):
            parts = []
            for key in ("type", "code", "message", "detail"):
                value = error.get(key)
                if isinstance(value, str) and value:
                    parts.append(value)
            text = ": ".join(parts) if parts else _error_text(error)
        else:
            text = _error_text(error)
        if text:
            messages.append(_clip(text, READER_ERROR_LIMIT))
    if not messages:
        for key in ("message", "detail"):
            value = document.get(key)
            if isinstance(value, str) and value:
                messages.append(_clip(value, READER_ERROR_LIMIT))
                break
    if not messages:
        return None
    return _clip("; ".join(messages), READER_DIAGNOSTIC_LIMIT)


def _reader_failure_detail(process):
    try:
        document = load_json(process.stdout or b"")
    except (RoutingError, ValueError, TypeError):
        document = None
    detail = _structured_reader_errors(document)
    if detail:
        return detail
    stderr = (process.stderr or b"").decode("utf-8", errors="replace")
    return _clip(stderr, READER_DIAGNOSTIC_LIMIT, tail=True)


def read_model(source, record=None, expected=None):
    """Read a retained record and/or invoke the operator-selected upstream reader."""
    if record is not None:
        try:
            result = read_json(record)
        except RoutingError:
            raise
        except (OSError, ValueError) as exc:
            # Malformed or unreadable retained input is a routing failure like
            # any other; callers and the CLI map RoutingError to exit 2.
            raise RoutingError(f"cannot read retained model record: {exc}") from exc
    else:
        require(source is not None, "model needs source or record")
        interpreter = os.environ.get("GNN_ROUTER_READER", sys.executable)
        try:
            result_process = subprocess.run(
                [interpreter, "-m", "gnn.model_record", str(source), "--compact"],
                capture_output=True,
                check=False,
                timeout=60,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise RoutingError(f"cannot run upstream GNN reader: {exc}") from exc
        if result_process.returncode != 0:
            message = "upstream GNN reader failed or model is noncompliant"
            detail = _reader_failure_detail(result_process)
            raise RoutingError(f"{message}: {detail}" if detail else message)
        try:
            result = load_json(result_process.stdout)
        except RoutingError:
            raise
        except ValueError as exc:
            raise RoutingError(f"invalid upstream GNN reader JSON: {exc}") from exc
    require(
        isinstance(result, dict) and result.get("schema") == "gnn-model-record/v1",
        "unsupported GNN model record",
    )
    reader = result.get("gnn")
    check_reader(reader)
    require(result.get("compliant") is True, "GNN model is noncompliant")
    # The record's verdicts are independent; a compliant summary does not imply
    # that the reader parsed the source or typechecked the model. See
    # skills/aii-validate-gnn-model-record/references/installed-reader.md.
    parse = result.get("parse")
    require(
        isinstance(parse, dict) and parse.get("success") is True,
        "GNN model record reports a failed parse",
    )
    compliance = result.get("compliance")
    require(
        isinstance(compliance, dict) and compliance.get("valid") is True,
        "GNN model record reports failed compliance",
    )
    typecheck = result.get("typecheck")
    require(
        isinstance(typecheck, dict) and typecheck.get("valid") is True,
        "GNN model record reports a failed typecheck",
    )
    identity = result.get("source")
    require(
        isinstance(identity, dict) and valid_digest(identity.get("sha256")),
        "model record needs a source digest",
    )
    source_digest = identity["sha256"]
    if source is not None:
        try:
            source_bytes = Path(source).read_bytes()
        except OSError as exc:
            raise RoutingError(f"cannot read model source: {exc}") from exc
        require(
            digest(source_bytes) == source_digest,
            "model source digest mismatch",
        )
    if expected is not None:
        require(source_digest == expected, "topology model digest mismatch")
    model = result.get("model")
    require(
        isinstance(model, dict) and isinstance(model.get("variables"), list),
        "model record needs variables",
    )
    return result


TYPES = {"string", "number", "integer", "boolean", "object", "array", "any"}


def numeric(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        # Some JSON integers exceed the range used by the floating-point reducers.
        return False


def normalized(row):
    """Rounding tolerance applies to the sum, never to an individual coordinate."""
    return (
        all(numeric(x) and 0 <= x <= 1 for x in row) and abs(math.fsum(row) - 1) < 1e-9
    )


def natural(value):
    if type(value) is int:
        return value >= 0
    return (
        type(value) is float
        and math.isfinite(value)
        and value >= 0
        and value.is_integer()
    )


def matches(value, kind):
    return {
        "any": True,
        "string": isinstance(value, str),
        "number": numeric(value),
        "integer": type(value) is int,
        "boolean": type(value) is bool,
        "array": isinstance(value, list),
        "object": isinstance(value, dict),
    }[kind]


def check_leaf_items(value, kind):
    if isinstance(value, list):
        return all(check_leaf_items(item, kind) for item in value)
    return matches(value, kind)


def check_shape(value, shape):
    if shape and (not isinstance(value, list) or len(value) != shape[0]):
        raise RoutingError(f"payload does not match shape {shape}")
    if shape:
        for item in value:
            check_shape(item, shape[1:])
    elif isinstance(value, list):
        raise RoutingError("payload exceeds declared rank")


def check_payload(value, port):
    require(matches(value, port["schema"]), f"payload must have type {port['schema']}")
    if "shape" in port:
        check_shape(value, port["shape"])
    if port.get("labels") and isinstance(value, list):
        require(
            len(value) == len(port["labels"]),
            "payload length differs from ordered labels",
        )
    if port.get("labels") and port["schema"] == "integer":
        require(
            0 <= value < len(port["labels"]),
            "categorical index outside labeled alphabet",
        )
    elif port["schema"] == "integer" and "categorical_size" in port:
        require(
            0 <= value < port["categorical_size"],
            "categorical index outside model dimension",
        )
    if "items" in port:
        require(
            isinstance(value, list) and all(matches(x, port["items"]) for x in value),
            f"payload elements must have type {port['items']}",
        )
    if "leaf_items" in port:
        require(
            check_leaf_items(value, port["leaf_items"]),
            f"payload elements must have type {port['leaf_items']}",
        )
