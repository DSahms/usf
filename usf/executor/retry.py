"""Per-attempt timeout runner (Slice 11).

The gateway call runs in a single-worker thread bounded by
``future.result(timeout=...)``; the SQLAlchemy session is only ever touched
in the calling thread. ``concurrent.futures.TimeoutError`` propagates to the
caller, which records the timeout outcome.
"""

from __future__ import annotations

import concurrent.futures

from usf.gateway.protocol import GatewayRequest, GatewayResponse, ModelGateway


class TimeoutGateway(ModelGateway):
    """Wrap a gateway so each ``complete`` is bounded by ``timeout_s``."""

    def __init__(self, inner: ModelGateway, timeout_s: float) -> None:
        self._inner = inner
        self._timeout_s = timeout_s

    def complete(self, request: GatewayRequest) -> GatewayResponse:
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            future = pool.submit(self._inner.complete, request)
            return future.result(timeout=self._timeout_s)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
