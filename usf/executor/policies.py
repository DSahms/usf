"""Validation policy registry (Slice 11). Only exact_match exists in Foundation."""

from __future__ import annotations

from collections.abc import Callable

from usf.domain.errors import ConfigNotFound

_POLICIES: dict[str, Callable[[bytes, str], bool]] = {
    "exact_match": lambda inp, out: out.encode("utf-8") == inp,
}


def check(policy: str, input_content: bytes, output_text: str) -> bool:
    """Return True when output_text satisfies the named policy."""
    try:
        fn = _POLICIES[policy]
    except KeyError:
        raise ConfigNotFound(
            f"unknown validation policy: {policy}", context={"policy": policy}
        ) from None
    return fn(input_content, output_text)
