"""Optional Langfuse tracing. On when LANGFUSE_PUBLIC_KEY is set; a no-op otherwise."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any


def _noop(*dargs: Any, **dkwargs: Any) -> Callable:
    if dargs and callable(dargs[0]) and not dkwargs:
        return dargs[0]

    def wrap(fn: Callable) -> Callable:
        return fn

    return wrap


if os.getenv("LANGFUSE_PUBLIC_KEY"):
    from langfuse import observe  # type: ignore[assignment]
else:
    observe = _noop
