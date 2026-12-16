from __future__ import annotations

import sys
import threading

from app import winservice


def main() -> int:
    command = (sys.argv[1] if len(sys.argv) > 1 else "status").lower()
    if not winservice.available():
        print("pywin32 is required: pip install pywin32")
        return 2
    if command == "install":
        ok, message = winservice.install()
    elif command == "start":
        ok, message = winservice.start()
    elif command == "stop":
        ok, message = winservice.stop()
    elif command == "remove":
        ok, message = winservice.remove()
    elif command == "status":
        print(winservice.status() or "not installed")
        return 0
    elif command == "run":
        import signal

        from app.service import run_engine

        print("Running PLC Logger engine in console mode (Ctrl+C to stop)")
        stop_event = threading.Event()
        reason = {"value": "service_stop"}

        def _handle_signal(_signum, _frame) -> None:
            stop_event.set()

        for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
            sig = getattr(signal, name, None)
            if sig is not None:
                try:
                    signal.signal(sig, _handle_signal)
                except (OSError, ValueError):
                    pass
        try:
            run_engine(stop_event, get_reason=lambda: reason["value"])
        except KeyboardInterrupt:
            stop_event.set()
        return 0
    else:
        print("Usage: python service.py install|start|stop|remove|status|run")
        return 1
    print("OK" if ok else f"ERROR: {message}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
