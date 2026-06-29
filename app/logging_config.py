import logging
import sys


def configure_logging(level: int = logging.INFO) -> None:
    """Minimal structured-ish logging to stdout.

    Next step for production: swap for JSON logs + OpenTelemetry tracing
    shipped to your observability backend.
    """
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    )
    root.addHandler(handler)
    root.setLevel(level)
