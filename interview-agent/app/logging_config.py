"""Central logging setup for the interview agent app."""

import logging

LOGGER_NAME = "app"


def configure_logging(level: int = logging.INFO) -> None:
    """Configures the root handler once so module loggers propagate to stdout."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def get_logger(name: str) -> logging.Logger:
    """Returns a logger under the app namespace."""
    return logging.getLogger(f"{LOGGER_NAME}.{name}")
