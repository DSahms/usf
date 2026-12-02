"""Context package assembly (Slice 11; naive — the real assembly arrives in slice 13)."""

from __future__ import annotations


def assemble_user_prompt(input_content: bytes) -> str:
    """Decode raw input bytes to the user prompt string."""
    return input_content.decode("utf-8")
