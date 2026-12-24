import pytest

from app.services.dependency_retest import (
    DependencyRemovalRejected,
    parse_manifest,
    validate_npm_removal,
)


def fixture():
    identity = {
        "name": "controlled-lab",
        "version": "1.0.0",
    }

    original = {
        **identity,
        "dependencies": {"lodash": "4.17.20"},
    }

    original_lock = {
        "lockfileVersion": 3,
        "packages": {
            "": dict(original),
            "node_modules/lodash": {
                "version": "4.17.20"
            },
        },
    }

    retest = dict(identity)

    retest_lock = {
        "lockfileVersion": 3,
        "packages": {"": dict(identity)},
    }

    return original, original_lock, retest, retest_lock


def validate(data):
    validate_npm_removal(
        *data,
        "lodash",
        "4.17.20",
    )


def test_verified_dependency_removal():
    validate(fixture())


def test_remaining_package_rejected():
    data = fixture()

    data[3]["packages"]["node_modules/lodash"] = {
        "version": "4.17.20"
    }

    with pytest.raises(DependencyRemovalRejected):
        validate(data)


@pytest.mark.parametrize("field", [
    "dependencies",
    "devDependencies",
    "optionalDependencies",
    "peerDependencies",
])
def test_remaining_declaration_rejected(field):
    data = fixture()

    data[2][field] = {"lodash": "4.17.20"}

    with pytest.raises(DependencyRemovalRejected):
        validate(data)


def test_changed_project_identity_rejected():
    data = fixture()

    data[2]["name"] = "unrelated-project"

    with pytest.raises(DependencyRemovalRejected):
        validate(data)


def test_wrong_original_version_rejected():
    data = fixture()

    data[1]["packages"]["node_modules/lodash"][
        "version"
    ] = "4.17.21"

    with pytest.raises(DependencyRemovalRejected):
        validate(data)


def test_unsupported_lockfile_rejected():
    data = fixture()

    data[3]["lockfileVersion"] = 2

    with pytest.raises(DependencyRemovalRejected):
        validate(data)


def test_duplicate_json_fields_rejected():
    with pytest.raises(DependencyRemovalRejected):
        parse_manifest(b'{"name":"first","name":"second"}')
