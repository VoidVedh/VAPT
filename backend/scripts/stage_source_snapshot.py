import argparse
import json

from uuid import UUID

from app.database.session import SessionLocal
from app.models.engagement import Engagement
from app.services.snapshot_storage import (
    DATA_ROOT,
    INTAKE,
    stage_snapshot,
    require_private_directory,
)


parser = argparse.ArgumentParser()

parser.add_argument(
    "--engagement-id",
    required=True,
    type=UUID,
)

parser.add_argument(
    "--prepare",
    action="store_true",
    help="Prepare the private intake directory.",
)

args = parser.parse_args()

engagement_id = str(args.engagement_id)

with SessionLocal() as db:
    engagement = db.get(
        Engagement,
        engagement_id,
    )

    if (
        engagement is None
        or engagement.environment != "lab"
        or "web" not in engagement.modules
    ):
        raise SystemExit(
            "[ERROR] Eligible web lab engagement required."
        )

require_private_directory(DATA_ROOT)
require_private_directory(INTAKE)

directory = INTAKE / engagement_id

require_private_directory(directory)

if args.prepare:
    print("[PASS] Private intake directory prepared.")
    print("[INFO] Place the approved local Git repository at:")
    print(directory / "repository")

else:
    metadata = stage_snapshot(engagement_id)

    print("[PASS] Source snapshot staged.")
    print(json.dumps(metadata, indent=2))

    print("[INFO] Authenticated registration is still required.")
