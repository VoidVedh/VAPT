#!/usr/bin/env python3

import argparse
import json
import os
import re

from pathlib import Path

os.umask(0o077)

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "engagements"

REDACTED = "[REDACTED]"

SENSITIVE_FIELDS = {
    "authorization",
    "proxyauthorization",
    "cookie",
    "cookies",
    "setcookie",
    "password",
    "passwd",
    "token",
    "accesstoken",
    "refreshtoken",
    "idtoken",
    "apikey",
    "xapikey",
    "xauthtoken",
    "clientsecret",
    "secret",
    "privatekey",
    "sessionid",
    "email",
    "match",
    "requestbody",
    "responsebody",
    "postdata",
    "body"
}


def normalize(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def redact_string(value):
    value = re.sub(
        r"(?im)^[ \t]*(authorization|proxy-authorization|cookie|set-cookie):[^\r\n]*",
        REDACTED,
        value
    )

    value = re.sub(
        r"(?i)\b(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+",
        REDACTED,
        value
    )

    value = re.sub(
        r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",
        REDACTED,
        value
    )

    value = re.sub(
        r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        REDACTED,
        value
    )

    value = re.sub(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
        REDACTED,
        value,
        flags=re.DOTALL
    )

    value = re.sub(
        r"(?i)([?&](?:token|access_token|api_key|password)=)[^&#\s]+",
        lambda match: match.group(1) + REDACTED,
        value
    )

    return value


def redact(value):
    if isinstance(value, dict):
        result = {}

        named_field = value.get("name")
        sensitive_named_field = (
            isinstance(named_field, str)
            and normalize(named_field) in SENSITIVE_FIELDS
        )

        for key, item in value.items():
            normalized = normalize(key)

            if (
                normalized in SENSITIVE_FIELDS
                or (normalized == "value" and sensitive_named_field)
                or (
                    normalized == "text"
                    and value.get("encoding") == "base64"
                )
            ):
                result[key] = REDACTED
            else:
                result[key] = redact(item)

        return result

    if isinstance(value, list):
        return [redact(item) for item in value]

    if isinstance(value, str):
        return redact_string(value)

    return value


parser = argparse.ArgumentParser()

parser.add_argument("--input", required=True, type=Path)
parser.add_argument("--output", required=True, type=Path)

args = parser.parse_args()

source = args.input.resolve()
destination = args.output.resolve()

if not (
    source.is_relative_to(PRIVATE)
    and destination.is_relative_to(PRIVATE)
):
    raise SystemExit("[ERROR] Both paths must be inside engagements/.")

if source == destination:
    raise SystemExit("[ERROR] Original evidence cannot be overwritten.")

for folder in destination.parents:
    if not folder.is_relative_to(PRIVATE):
        continue

    if (
        (folder / "assessment-manifest.json").exists()
        or (folder / "assessment-manifest.pre.json").exists()
    ):
        raise SystemExit("[ERROR] Output cannot modify an assessment run.")

try:
    data = json.loads(source.read_text(encoding="utf-8"))

    sanitized = json.dumps(
        redact(data),
        indent=2,
        ensure_ascii=False,
        allow_nan=False
    )

    with destination.open("x", encoding="utf-8") as file:
        file.write(sanitized + "\n")

except (OSError, ValueError) as error:
    raise SystemExit(f"[ERROR] Redaction failed: {error}")

print("[PASS] Sanitized JSON copy generated.")
print("[INFO] Original evidence preserved.")
