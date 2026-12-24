import subprocess
import sys
import textwrap

from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    sys.platform != "linux",
    reason="Linux worker supervision required.",
)


ORPHAN_SCRIPT = (
    "import subprocess, sys; "
    "subprocess.Popen("
    "[sys.executable, '-c', "
    "'import time; time.sleep(20)'], "
    "start_new_session=True)"
)


def probe(body):
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            textwrap.dedent(body),
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=20,
    )

    assert result.returncode == 0, (
        result.stdout + result.stderr
    )


def test_guard_activation():
    probe("""
        from app.services.worker_process_guard import (
            activate_process_guard,
            subreaper_enabled,
        )

        guard = activate_process_guard()

        assert subreaper_enabled()
        assert guard.is_quiescent()
    """)


def test_orphaned_descendant_adopted_and_stopped():
    probe(f"""
        import subprocess
        import sys

        from app.services.worker_process_guard import (
            activate_process_guard,
        )

        guard = activate_process_guard()

        try:
            process = subprocess.Popen([
                sys.executable,
                "-c",
                {ORPHAN_SCRIPT!r},
            ])

            assert process.wait(timeout=3) == 0

            assert not guard.is_quiescent()

            guard.terminate_and_confirm()

            assert guard.is_quiescent()
        finally:
            guard.terminate_and_confirm()
    """)


def test_monitored_process_leak_rejected():
    probe(f"""
        import sys
        import tempfile

        from pathlib import Path

        from app.services.worker_process_guard import (
            activate_process_guard,
        )
        from app.services.scanner_process import (
            ScannerProcessLeak,
            run_monitored_process,
        )

        guard = activate_process_guard()

        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)

                try:
                    run_monitored_process(
                        [
                            sys.executable,
                            "-c",
                            {ORPHAN_SCRIPT!r},
                        ],
                        working_directory=root,
                        log_file=root / "console.log",
                        heartbeat=lambda: None,
                        timeout_seconds=5,
                    )

                except ScannerProcessLeak:
                    pass

                else:
                    raise AssertionError(
                        "Orphaned descendant was accepted."
                    )

            assert guard.is_quiescent()

        finally:
            guard.terminate_and_confirm()
    """)


def test_timeout_leaves_no_child_process():
    probe("""
        import sys
        import tempfile

        from pathlib import Path

        from app.services.worker_process_guard import (
            activate_process_guard,
        )
        from app.services.scanner_process import (
            ScannerTimeout,
            run_monitored_process,
        )

        guard = activate_process_guard()

        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)

                try:
                    run_monitored_process(
                        [
                            sys.executable,
                            "-c",
                            "import time; time.sleep(20)",
                        ],
                        working_directory=root,
                        log_file=root / "console.log",
                        heartbeat=lambda: None,
                        timeout_seconds=0.2,
                    )

                except ScannerTimeout:
                    pass

                else:
                    raise AssertionError(
                        "Scanner timeout not raised."
                    )

            assert guard.is_quiescent()

        finally:
            guard.terminate_and_confirm()
    """)


def test_heartbeat_failure_stops_process():
    probe("""
        import sys
        import tempfile

        from pathlib import Path

        from app.services.worker_process_guard import (
            activate_process_guard,
        )
        from app.services.scanner_process import (
            run_monitored_process,
        )

        guard = activate_process_guard()

        calls = [0]

        def heartbeat():
            calls[0] += 1

            if calls[0] > 1:
                raise RuntimeError("synthetic lease rejection")

        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)

                try:
                    run_monitored_process(
                        [
                            sys.executable,
                            "-c",
                            "import time; time.sleep(20)",
                        ],
                        working_directory=root,
                        log_file=root / "console.log",
                        heartbeat=heartbeat,
                        heartbeat_seconds=0.1,
                        timeout_seconds=5,
                    )

                except RuntimeError as exc:
                    assert str(exc) == "synthetic lease rejection"

                else:
                    raise AssertionError(
                        "Heartbeat failure was ignored."
                    )

            assert guard.is_quiescent()

        finally:
            guard.terminate_and_confirm()
    """)
