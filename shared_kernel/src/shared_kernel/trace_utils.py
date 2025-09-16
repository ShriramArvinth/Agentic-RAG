"""Trace propagation utilities.

Contract:
  * All functions receive a trace dict with at least an 'id' key.
  * Only request ingestion (API boundary) or explicit service startup may create
    a brand new trace id.
  * Internal modules must NEVER silently mint new UUIDs. If a trace is missing
    or malformed, we inject a deterministic dummy id and emit a WARN so that
    upstream code can be fixed.

Warning Codes:
  * 9101 – Missing trace object supplied (None/Falsey). Injected dummy.
  * 9102 – Malformed trace missing 'id'. Patched with dummy id.
"""

from __future__ import annotations

from typing import Optional, Dict, Any

from .error_logger import log_error, Error, Severity

_DUMMY_TRACE_ID = "missing-trace"


def ensure_trace(trace: Optional[Dict[str, Any]], function_name: str) -> Dict[str, Any]:
    """Validate and normalize an incoming trace.

    If trace is None/Falsey => create dummy and log WARN (code 9101).
    If trace lacks 'id' => patch id with dummy and log WARN (code 9102).
    Always sets/updates the 'function' field to the provided function_name if absent.

    Returns the (possibly modified) trace dict for continued propagation.
    """
    if not trace:
        # Construct minimal dummy trace
        dummy = {"id": _DUMMY_TRACE_ID, "function": function_name}
        log_error(
            dummy,
            Error(
                module="trace",
                code=9101,
                description="Missing trace supplied; injected dummy trace id",
                exception=Exception("TraceMissing"),
            ),
            Severity.WARN,
        )
        return dummy

    # Mutate in place (intentional) so callers holding reference see consistent structure
    if "id" not in trace:
        trace["id"] = _DUMMY_TRACE_ID
        log_error(
            trace,
            Error(
                module="trace",
                code=9102,
                description="Malformed trace missing 'id'; patched with dummy id",
                exception=Exception("TraceMalformed"),
            ),
            Severity.WARN,
        )

    # Optionally add/update function name for better downstream logging context
    if "function" not in trace:
        trace["function"] = function_name
    return trace


__all__ = ["ensure_trace"]
