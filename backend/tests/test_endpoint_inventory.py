from types import SimpleNamespace

import pytest

from app.services.endpoint_inventory import (
    EndpointInventoryRejected,
    normalize_noir_routes,
    correlate_sast_candidates,
)


@pytest.fixture
def source(tmp_path):
    root = tmp_path / "source"
    root.mkdir(mode=0o700)

    public = root / "public"
    public.mkdir(mode=0o700)

    file = public / "index.php"
    file.write_text("<?php echo 'fixture';")
    file.chmod(0o600)

    return root


def endpoint(
    route="/index.php",
    method="GET",
    path="/source/public/index.php",
):
    return {
        "url": route,
        "method": method,
        "protocol": "http",
        "details": {
            "code_paths": [{"path": path}],
        },
    }


def normalize(source, items, engagement="engagement-a"):
    return normalize_noir_routes(
        engagement,
        {"endpoints": items, "errors": []},
        source,
    )


def test_endpoint_source_location(source):
    result = normalize(source, [endpoint()])

    assert len(result.endpoints) == 1
    assert result.endpoints[0].method == "GET"
    assert result.endpoints[0].route == "/index.php"

    assert result.endpoints[0].source_files == (
        "public/index.php",
    )


def test_duplicate_endpoints_removed(source):
    result = normalize(
        source, [endpoint(), endpoint()]
    )

    assert result.reported_endpoint_count == 2
    assert result.duplicate_endpoint_count == 1
    assert len(result.endpoints) == 1


def test_different_http_methods_preserved(source):
    result = normalize(
        source,
        [endpoint(), endpoint(method="POST")],
    )

    assert {x.method for x in result.endpoints} == {
        "GET", "POST"
    }


@pytest.mark.parametrize(
    "route",
    [
        "https://example.invalid/path",
        "//example.invalid/path",
        "/index.php?token=fixture",
        "/index.php#fragment",
        "/invalid path",
        "/invalid\\path",
    ],
)
def test_unsupported_routes_not_promoted(source, route):
    result = normalize(source, [endpoint(route=route)])

    assert result.omitted_endpoint_count == 1
    assert not result.endpoints


def test_unverified_source_path_rejected(source):
    result = normalize(
        source,
        [endpoint(path="/source/../outside.php")],
    )

    assert len(result.endpoints) == 1
    assert result.endpoints[0].source_files == ()
    assert result.unmapped_endpoint_count == 1
    assert result.rejected_source_reference_count == 1


def test_deterministic_fingerprint(source):
    first = normalize(source, [endpoint()])
    second = normalize(source, [endpoint()])

    assert first == second


def test_engagement_scoped_fingerprint(source):
    first = normalize(
        source, [endpoint()], "engagement-a"
    )

    second = normalize(
        source, [endpoint()], "engagement-b"
    )

    assert (
        first.endpoints[0].fingerprint
        != second.endpoints[0].fingerprint
    )


def test_exact_source_file_association(source):
    routes = normalize(source, [endpoint()])

    candidates = [
        SimpleNamespace(
            scanner="opengrep",
            category="sast",
            file="public/index.php",
            fingerprint="a" * 64,
        ),
        SimpleNamespace(
            scanner="opengrep",
            category="sast",
            file="other/index.php",
            fingerprint="b" * 64,
        ),
        SimpleNamespace(
            scanner="trivy",
            category="dependency",
            file="public/index.php",
            fingerprint="c" * 64,
        ),
    ]

    associations = correlate_sast_candidates(
        routes, candidates
    )

    assert len(associations) == 1
    assert associations[0].finding_fingerprint == "a" * 64

    assert (
        associations[0].association_type
        == "same_source_file"
    )


def test_invalid_report_rejected(source):
    with pytest.raises(EndpointInventoryRejected):
        normalize_noir_routes(
            "engagement-a",
            {"endpoints": None, "errors": []},
            source,
        )
