"""Application entry point."""

import argparse
import threading

import uvicorn

from app.api.app import create_app
from app.core.config import get_settings
from app.core.logging_config import setup_logging

settings = get_settings()
logger = setup_logging(level=settings.log_level)
app = create_app()


def run_api() -> None:
    """Start FastAPI server."""
    last_error = None
    for port in range(settings.api_port, settings.api_port + 6):
        try:
            uvicorn.run(
                "main:app",
                host=settings.api_host,
                port=port,
                reload=settings.debug,
            )
            return
        except OSError as exc:
            last_error = exc
            if port == settings.api_port + 5:
                raise
    if last_error is not None:
        raise last_error


def run_gradio() -> None:
    """Start Gradio UI."""
    from app.ui.gradio_app import launch_ui

    launch_ui()


def run_both() -> None:
    """Run API and Gradio UI concurrently."""
    api_thread = threading.Thread(target=run_api, daemon=True)
    api_thread.start()
    run_gradio()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=settings.app_name)
    parser.add_argument(
        "--mode",
        choices=["api", "ui", "both"],
        default="both",
        help="Run API only, UI only, or both services.",
    )
    args = parser.parse_args()

    if args.mode == "api":
        run_api()
    elif args.mode == "ui":
        run_gradio()
    else:
        run_both()
