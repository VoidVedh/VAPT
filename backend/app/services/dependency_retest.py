import hashlib
import json
import re
import tarfile
import tempfile

from app.services import snapshot_storage

from app.services.snapshot_binding import (
    verify_registered_snapshot,
)

from app.services.source_extraction import (
    canonical_uuid,
    copy_verified_archive,
    private_directory,
    safe_member_parts,
)


MAX_MANIFEST_BYTES = 2 * 1024 * 1024

DEPENDENCY_FIELDS = (
    "dependencies",
    "devDependencies",
    "optionalDependencies",
    "peerDependencies",
)

ALTERNATIVE_MANIFESTS = {
    "npm-shrinkwrap.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lock",
    "bun.lockb",
}


class DependencyRemovalRejected(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise DependencyRemovalRejected(reason)


def unique_json_object(pairs):
    result = {}

    for key, value in pairs:
        require(key not in result, "Duplicate JSON field.")
        result[key] = value

    return result


def parse_manifest(raw):
    require(
        len(raw) <= MAX_MANIFEST_BYTES,
        "Manifest exceeds verification limit.",
    )

    result = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=unique_json_object,
    )

    require(
        isinstance(result, dict),
        "Invalid npm manifest.",
    )

    return result


def read_verified_npm_manifests(snapshot):
    snapshot_id = canonical_uuid(snapshot.id)

    verify_registered_snapshot(snapshot)

    private_directory(snapshot_storage.DATA_ROOT)
    private_directory(snapshot_storage.STORE)

    archive_path = (
        snapshot_storage.STORE / f"{snapshot_id}.tar"
    )

    expected = {"package.json", "package-lock.json"}

    extracted = {}
    seen = set()

    with tempfile.TemporaryFile(
        mode="w+b",
        dir=snapshot_storage.DATA_ROOT,
    ) as archive_copy:

        copy_verified_archive(
            archive_path,
            archive_copy,
            snapshot.archive_size_bytes,
            snapshot.archive_sha256,
        )

        archive_copy.seek(0)

        with tarfile.open(
            fileobj=archive_copy,
            mode="r:",
        ) as archive:

            for member in archive:
                if member.isdir():
                    continue

                require(
                    member.isfile(),
                    "Unsupported archive member.",
                )

                parts = safe_member_parts(member.name)
                name = "/".join(parts)
                basename = parts[-1]

                require(
                    name not in seen,
                    "Duplicate archive member.",
                )

                seen.add(name)

                require(
                    "node_modules" not in parts,
                    "Vendored dependency tree requires review.",
                )

                require(
                    basename not in ALTERNATIVE_MANIFESTS,
                    "Alternative dependency manifest requires review.",
                )

                if basename not in expected:
                    continue

                require(
                    name in expected,
                    "Additional npm project requires review.",
                )

                require(
                    0 < member.size <= MAX_MANIFEST_BYTES,
                    "Invalid npm manifest size.",
                )

                stream = archive.extractfile(member)

                require(
                    stream is not None,
                    "Manifest unavailable.",
                )

                with stream:
                    raw = stream.read(
                        MAX_MANIFEST_BYTES + 1
                    )

                require(
                    len(raw) == member.size,
                    "Manifest size mismatch.",
                )

                extracted[name] = {
                    "data": parse_manifest(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }

    require(
        set(extracted) == expected,
        "Required npm manifests unavailable.",
    )

    return extracted


def require_empty_declarations(document):
    for field in DEPENDENCY_FIELDS:
        require(
            field not in document
            or document[field] == {},
            "Dependency declaration remains.",
        )

    for field in (
        "bundleDependencies",
        "bundledDependencies",
    ):
        require(
            field not in document
            or document[field] == [],
            "Bundled dependency declaration remains.",
        )

    require(
        "workspaces" not in document,
        "Workspace dependency verification required.",
    )


def validate_npm_removal(
    original_manifest,
    original_lock,
    retest_manifest,
    retest_lock,
    package,
    version,
):
    require(
        isinstance(package, str)
        and re.fullmatch(
            r"(?:@[a-z0-9_.-]+/)?[a-z0-9_.-]+",
            package,
        ),
        "Unsupported npm package identity.",
    )

    require(
        original_lock.get("lockfileVersion") == 3
        and retest_lock.get("lockfileVersion") == 3,
        "Unsupported lockfile format.",
    )

    original_packages = original_lock.get("packages")
    retest_packages = retest_lock.get("packages")

    package_key = f"node_modules/{package}"

    require(
        isinstance(original_packages, dict)
        and set(original_packages) == {"", package_key},
        "Original dependency inventory requires review.",
    )

    require(
        isinstance(retest_packages, dict)
        and set(retest_packages) == {""},
        "Retest dependency inventory is not empty.",
    )

    old_root = original_packages[""]
    new_root = retest_packages[""]
    old_package = original_packages[package_key]

    require(
        all(isinstance(item, dict) for item in (
            old_root, new_root, old_package
        )),
        "Invalid lockfile inventory.",
    )

    require(
        original_manifest.get("dependencies") == {
            package: version
        }
        and old_root.get("dependencies") == {
            package: version
        }
        and old_package.get("version") == version
        and old_package.get("name", package) == package,
        "Original dependency identity mismatch.",
    )

    for document in (original_manifest, old_root):
        remaining = dict(document)
        remaining.pop("dependencies", None)
        require_empty_declarations(remaining)

    for document in (retest_manifest, new_root):
        require_empty_declarations(document)

    for lock in (original_lock, retest_lock):
        require(
            not lock.get("dependencies"),
            "Unexpected legacy dependency inventory.",
        )

    for field in ("name", "version"):
        value = original_manifest.get(field)

        require(
            isinstance(value, str)
            and bool(value)
            and old_root.get(field) == value
            and retest_manifest.get(field) == value
            and new_root.get(field) == value,
            "npm project identity changed.",
        )


def verify_dependency_removal(
    original_snapshot,
    retest_snapshot,
    candidate,
):
    require(
        original_snapshot.engagement_id
        == retest_snapshot.engagement_id
        and original_snapshot.id != retest_snapshot.id
        and original_snapshot.git_commit
        != retest_snapshot.git_commit,
        "Invalid retest source relationship.",
    )

    require(
        candidate.scanner == "trivy"
        and candidate.category == "dependency"
        and candidate.ecosystem == "npm"
        and candidate.file == "package-lock.json",
        "Unsupported targeted verification method.",
    )

    original = read_verified_npm_manifests(
        original_snapshot
    )

    retest = read_verified_npm_manifests(
        retest_snapshot
    )

    validate_npm_removal(
        original["package.json"]["data"],
        original["package-lock.json"]["data"],
        retest["package.json"]["data"],
        retest["package-lock.json"]["data"],
        candidate.package,
        candidate.installed_version,
    )

    return {
        "method": "npm_declared_dependency_removed",
        "package": candidate.package,
        "original_version": candidate.installed_version,
        "target": candidate.file,
        "original_archive_sha256":
            original_snapshot.archive_sha256,
        "retest_archive_sha256":
            retest_snapshot.archive_sha256,
        "original_package_json_sha256":
            original["package.json"]["sha256"],
        "original_lockfile_sha256":
            original["package-lock.json"]["sha256"],
        "retest_package_json_sha256":
            retest["package.json"]["sha256"],
        "retest_lockfile_sha256":
            retest["package-lock.json"]["sha256"],
    }
