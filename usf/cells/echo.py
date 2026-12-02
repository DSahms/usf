"""EchoCell: trivial cell that returns its input (Slice 7.5).

NOT frozen. Exists so the walking skeleton can prove the wiring end to end.
"""

from __future__ import annotations


class EchoCell:
    def invoke(self, data: bytes) -> bytes:
        return data
