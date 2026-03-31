"""Logging configuration for Nerdit."""

import logging
import sys


def setup_logging(level: str = "info") -> None:
    """Configure stdlib logging with the given level."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stderr,
    )
