"""Run the API using the validated HEH host/port settings."""

import uvicorn

from heh_api.core.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "heh_api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        log_level=settings.log_level.lower(),
        server_header=False,
        proxy_headers=False,
        access_log=False,  # RequestContextMiddleware emits route templates without client URLs.
    )


if __name__ == "__main__":
    main()
