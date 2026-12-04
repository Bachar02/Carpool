"""Local server: ``uv run python -m carpool_eval``.

Binds to 127.0.0.1:8000 with uvicorn's access log disabled (it records client IPs and full
request lines; ADR-0005) and without the ``Server`` header. Production hosting is decided in M5.
"""

from __future__ import annotations

import uvicorn

from carpool_eval.main import create_app


def run() -> None:
    uvicorn.run(
        create_app(),
        host="127.0.0.1",
        port=8000,
        access_log=False,
        server_header=False,
        proxy_headers=False,
    )


if __name__ == "__main__":
    run()
