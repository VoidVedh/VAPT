import ctypes
import os
import signal
import sys
import time

from pathlib import Path


PR_SET_CHILD_SUBREAPER = 36
PR_GET_CHILD_SUBREAPER = 37

# Linux wait option covering ordinary and clone children.
WAIT_ALL_CHILDREN = 0x40000000


class ProcessGuardUnconfirmed(Exception):
    pass


_active_guard = None


def prctl(option, argument):
    libc = ctypes.CDLL(None, use_errno=True)

    libc.prctl.argtypes = [
        ctypes.c_int,
        ctypes.c_ulong,
        ctypes.c_ulong,
        ctypes.c_ulong,
        ctypes.c_ulong,
    ]

    libc.prctl.restype = ctypes.c_int

    result = libc.prctl(
        option, argument, 0, 0, 0
    )

    if result != 0:
        raise ProcessGuardUnconfirmed(
            "Linux process supervision unavailable. "
            f"errno={ctypes.get_errno()}"
        )


def subreaper_enabled():
    value = ctypes.c_int()

    prctl(
        PR_GET_CHILD_SUBREAPER,
        ctypes.addressof(value),
    )

    return value.value == 1


def direct_children():
    owner = os.getpid()

    path = Path(
        f"/proc/self/task/{owner}/children"
    )

    try:
        return {
            int(value)
            for value in path.read_text().split()
        }
    except FileNotFoundError:
        # Fallback for kernels without the children interface.
        children = set()

        for entry in Path("/proc").iterdir():
            if not entry.name.isdecimal():
                continue

            try:
                stat = (entry / "stat").read_text()

                fields = stat.rsplit(")", 1)[1].split()

                parent = int(fields[1])

                if parent == owner:
                    children.add(int(entry.name))

            except (
                OSError,
                IndexError,
                ValueError,
            ):
                continue

        return children

    except (OSError, ValueError):
        raise ProcessGuardUnconfirmed(
            "Unable to inspect worker child processes."
        ) from None


def validate_dedicated_process():
    if sys.platform != "linux":
        raise ProcessGuardUnconfirmed(
            "Linux worker runtime required."
        )

    try:
        tasks = list(
            Path("/proc/self/task").iterdir()
        )
    except OSError:
        raise ProcessGuardUnconfirmed(
            "Worker thread isolation cannot be verified."
        ) from None

    if len(tasks) != 1:
        raise ProcessGuardUnconfirmed(
            "Dedicated single-threaded worker required."
        )

    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ProcessGuardUnconfirmed(
            "Unexpected child process signal handler."
        )


class WorkerProcessGuard:
    def __init__(self):
        self.owner_pid = os.getpid()

    def assert_owner(self):
        if os.getpid() != self.owner_pid:
            raise ProcessGuardUnconfirmed(
                "Process guard owner changed."
            )

        validate_dedicated_process()

        if not subreaper_enabled():
            raise ProcessGuardUnconfirmed(
                "Child subreaper is no longer enabled."
            )

    def is_quiescent(self):
        self.assert_owner()

        while True:
            try:
                pid, _ = os.waitpid(
                    -1,
                    os.WNOHANG | WAIT_ALL_CHILDREN,
                )

            except ChildProcessError:
                return True

            except InterruptedError:
                continue

            except OSError:
                raise ProcessGuardUnconfirmed(
                    "Unable to verify child termination."
                ) from None

            if pid == 0:
                return False

            # Reap exited children and continue checking.

    def terminate_and_confirm(self):
        self.assert_owner()

        for sig in (signal.SIGTERM, signal.SIGKILL):
            deadline = time.monotonic() + 3

            while True:
                if self.is_quiescent():
                    return

                for pid in direct_children():
                    if pid <= 1 or pid == self.owner_pid:
                        raise ProcessGuardUnconfirmed(
                            "Invalid monitored child identity."
                        )

                    try:
                        os.kill(pid, sig)

                    except ProcessLookupError:
                        continue

                    except PermissionError:
                        raise ProcessGuardUnconfirmed(
                            "Unable to terminate worker child."
                        ) from None

                if time.monotonic() >= deadline:
                    break

                time.sleep(0.1)

        if not self.is_quiescent():
            raise ProcessGuardUnconfirmed(
                "Worker subprocess termination unconfirmed."
            )


def activate_process_guard():
    global _active_guard

    validate_dedicated_process()

    if _active_guard is not None:
        _active_guard.assert_owner()
        return _active_guard

    if direct_children():
        raise ProcessGuardUnconfirmed(
            "Worker already owns child processes."
        )

    prctl(PR_SET_CHILD_SUBREAPER, 1)

    guard = WorkerProcessGuard()

    if not guard.is_quiescent():
        raise ProcessGuardUnconfirmed(
            "Worker is not initially quiescent."
        )

    _active_guard = guard

    return guard


def current_process_guard():
    if (
        _active_guard is not None
        and _active_guard.owner_pid == os.getpid()
    ):
        return _active_guard

    return None
