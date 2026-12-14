"""Process entry: config check and Slack agent runtime."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from settings import ConfigValidationError, format_check_result, load_settings

logger = logging.getLogger(__name__)


def check_config() -> int:
    try:
        settings = load_settings()
    except ConfigValidationError as exc:
        for message in exc.messages:
            print(f"Configuration error: {message}", file=sys.stderr)
        return 1
    print(format_check_result(settings))
    return 0


async def run_app() -> None:
    from app_compose import build_execution_stack
    from integrations.slack import SlackService

    settings = load_settings()
    *_, engine = build_execution_stack(settings)
    service = SlackService(settings, engine=engine, enable_socket_mode=True)
    try:
        await service.start()
        await service.wait()
    finally:
        await service.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Personal agents Slack runtime")
    parser.add_argument(
        "--check-config",
        action="store_true",
        help="Validate configuration and exit",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    if args.check_config:
        return check_config()
    try:
        asyncio.run(run_app())
    except ConfigValidationError as exc:
        for message in exc.messages:
            logger.error("Configuration error: %s", message)
        return 1
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
