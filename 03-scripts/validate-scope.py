#!/usr/bin/env python3

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

LAB_ORIGINS = {
    "http://127.0.0.1:3000",
    "http://juice-shop:3000",
}

LAB_MODES = {"baseline"}


def reject_duplicate_keys(pairs):
    result = {}

    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON keys are not allowed.")

        result[key] = value

    return result


def reject_nonfinite_value(value):
    raise ValueError("Invalid non-finite JSON value.")


def validate_scope(scope, target, mode):
    if not isinstance(scope, dict):
        raise ValueError("Invalid scope structure.")

    if type(scope.get("schema_version")) is not int:
        raise ValueError("Invalid schema version.")

    if scope["schema_version"] != 1:
        raise ValueError("Unsupported schema version.")

    if scope.get("environment") != "lab":
        raise ValueError("Only local lab assessments are supported.")

    engagement = scope.get("engagement_id")

    if not isinstance(engagement, str) or not engagement.strip():
        raise ValueError("Missing engagement ID.")

    authorization = scope.get("authorization")

    if not isinstance(authorization, dict):
        raise ValueError("Missing authorization.")

    if authorization.get("approved") is not True:
        raise ValueError("Assessment is not approved.")

    reference = authorization.get("approval_reference")

    if not isinstance(reference, str) or not reference.strip():
        raise ValueError("Missing approval reference.")

    expires = authorization.get("expires_at")

    if not isinstance(expires, str):
        raise ValueError("Missing authorization expiry.")

    expiry = datetime.fromisoformat(expires.replace("Z", "+00:00"))

    if expiry.tzinfo is None:
        raise ValueError("Expiry must include a timezone.")

    if expiry <= datetime.now(timezone.utc):
        raise ValueError("Authorization has expired.")

    origins = scope.get("allowed_origins")

    if not isinstance(origins, list) or not origins:
        raise ValueError("No approved origins.")

    if any(
        not isinstance(origin, str) or origin not in LAB_ORIGINS
        for origin in origins
    ):
        raise ValueError("Scope contains unsupported origins.")

    if target not in origins:
        raise ValueError("Target is outside the approved scope.")

    modes = scope.get("allowed_assessment_modes")

    if not isinstance(modes, list) or not modes:
        raise ValueError("No approved assessment modes.")

    if any(
        not isinstance(item, str) or item not in LAB_MODES
        for item in modes
    ):
        raise ValueError("Unsupported assessment mode.")

    if mode not in modes:
        raise ValueError("Assessment mode is not approved.")

    if scope.get("allow_cross_origin_redirects") is not False:
        raise ValueError("Cross-origin redirects are not permitted.")


def main():
    parser = argparse.ArgumentParser(
        description="Web VAPT local lab scope validator"
    )

    parser.add_argument("--scope", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--mode", required=True)

    args = parser.parse_args()

    try:
        scope = json.loads(
            Path(args.scope).read_text(encoding="utf-8"),
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_nonfinite_value
        )

        validate_scope(scope, args.target, args.mode)

    except (OSError, ValueError, OverflowError) as error:
        print(f"[DENIED] Scope validation failed: {error}")
        return 2

    print("[PASS] Assessment passed scope preflight validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
