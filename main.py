"""Application entry point."""

import argparse
import socket
import threading
import time

import requests
import uvicorn

from app.api.app import create_app
from app.core.config import get_settings
from app.core.logging_config import setup_logging

settings = get_settings()
logger = setup_logging(level=settings.log_level)
app = create_app()


def _find_available_port(host: str, start_port: int, attempts: int = 6) -> int:
    """Return the first available port in range [start_port, start_port + attempts)."""
    bind_host = "127.0.0.1" if host in {"0.0.0.0", "::"} else host
    for port in range(start_port, start_port + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((bind_host, port))
                return port
            except OSError:
                continue
    raise OSError(f"No available port found for host {bind_host} from {start_port}.")


def _wait_for_api_ready(host: str, port: int, timeout_seconds: int = 30) -> bool:
    """Poll health endpoint until API is reachable or timeout expires."""
    probe_host = "127.0.0.1" if host == "0.0.0.0" else host
    url = f"http://{probe_host}:{port}/Health-check"
    deadline = time.time() + timeout_seconds

    while time.time() < deadline:
        try:
            response = requests.get(url, timeout=2)
            if response.status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(0.4)

    return False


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
    selected_api_port = _find_available_port(settings.api_host, settings.api_port)
    if selected_api_port != settings.api_port:
        logger.warning(
            "Default API port %s unavailable. Switching to %s.",
            settings.api_port,
            selected_api_port,
        )
    settings.api_port = selected_api_port

    selected_ui_port = _find_available_port("127.0.0.1", settings.gradio_port)
    if selected_ui_port != settings.gradio_port:
        logger.warning(
            "Default Gradio port %s unavailable. Switching to %s.",
            settings.gradio_port,
            selected_ui_port,
        )
    settings.gradio_port = selected_ui_port

    api_thread = threading.Thread(target=run_api, daemon=True)
    api_thread.start()

    if not _wait_for_api_ready(settings.api_host, settings.api_port):
        logger.warning(
            "API did not become healthy before UI launch. UI actions may fail until backend is ready."
        )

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
