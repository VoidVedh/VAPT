import argparse
import json

from dataclasses import asdict
from uuid import UUID

from app.database.session import SessionLocal

from app.services.worker_loop import (
    inspect_interrupted_jobs,
)
from app.services.finding_ingestion import (
    ingest_completed_findings,
)


def main():
    parser = argparse.ArgumentParser(
        description="VAPT worker operator inspection"
    )

    parser.add_argument(
        "--retry-import",
        type=UUID,
    )

    args = parser.parse_args()

    if args.retry_import is not None:
        try:
            with SessionLocal() as db:
                result = ingest_completed_findings(
                    db,
                    str(args.retry_import),
                )

            print(json.dumps(asdict(result), indent=2))

            return 0

        except Exception as error:
            print(json.dumps({
                "status": "import_retry_failed",
                "errorType": type(error).__name__,
            }, indent=2))

            return 1

    interrupted = inspect_interrupted_jobs(
        SessionLocal
    )

    print(json.dumps({
        "status": (
            "intervention_required"
            if interrupted else "clear"
        ),
        "interruptedJobs": [
            asdict(item)
            for item in interrupted
        ],
    }, indent=2))

    return 1 if interrupted else 0


if __name__ == "__main__":
    raise SystemExit(main())
