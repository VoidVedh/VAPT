import os
import signal
import subprocess
import time


class ScannerTimeout(Exception):
    """Scanner exceeded its execution deadline."""


class ProcessStopUnconfirmed(Exception):
    """Scanner supervisor could not confirm process exit."""


class ScannerProcessLeak(Exception):
    """A surviving scanner descendant was detected and stopped."""


def verify_worker_process_cleanup():
    from app.services.worker_process_guard import (
        ProcessGuardUnconfirmed,
        current_process_guard,
    )

    guard = current_process_guard()

    if guard is None:
        return

    try:
        if guard.is_quiescent():
            return

        guard.terminate_and_confirm()

    except ProcessGuardUnconfirmed:
        raise ProcessStopUnconfirmed(
            "Dedicated worker cleanup could not be confirmed."
        ) from None

    raise ScannerProcessLeak(
        "Scanner left surviving descendant processes."
    )


def stop_process(process):
    if process.poll() is not None:
        return

    try:
        os.killpg(
            process.pid,
            signal.SIGTERM,
        )

    except ProcessLookupError:
        pass

    try:
        process.wait(timeout=3)
        return

    except subprocess.TimeoutExpired:
        pass

    try:
        os.killpg(
            process.pid,
            signal.SIGKILL,
        )

    except ProcessLookupError:
        pass

    try:
        process.wait(timeout=3)

    except subprocess.TimeoutExpired:
        raise ProcessStopUnconfirmed(
            "Scanner process termination could not be confirmed."
        ) from None


def run_monitored_process(
    argv,
    *,
    working_directory,
    log_file,
    heartbeat,
    timeout_seconds=60,
    heartbeat_seconds=5,
):
    if (
        not argv
        or not os.path.isabs(argv[0])
        or timeout_seconds <= 0
        or heartbeat_seconds <= 0
    ):
        raise ValueError(
            "Invalid internal scanner execution configuration."
        )

    # Authorization must still be valid before starting a process.
    heartbeat()

    descriptor = os.open(
        log_file,
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | os.O_NOFOLLOW,
        0o600,
    )

    with os.fdopen(descriptor, "wb") as output:
        process = subprocess.Popen(
            argv,
            cwd=working_directory,
            env={
                "PATH": "/usr/bin:/bin",
                "LANG": "C",
            },
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            shell=False,
            close_fds=True,
            start_new_session=True,
            umask=0o077,
        )

        deadline = time.monotonic() + timeout_seconds

        next_heartbeat = (
            time.monotonic() + heartbeat_seconds
        )

        try:
            while True:
                result = process.poll()

                if result is not None:
                    heartbeat()
                    return result

                now = time.monotonic()

                if now >= deadline:
                    raise ScannerTimeout(
                        "Scanner execution deadline exceeded."
                    )

                if now >= next_heartbeat:
                    heartbeat()

                    next_heartbeat = (
                        time.monotonic()
                        + heartbeat_seconds
                    )

                time.sleep(0.2)

        finally:
            try:
                stop_process(process)
            finally:
                verify_worker_process_cleanup()
