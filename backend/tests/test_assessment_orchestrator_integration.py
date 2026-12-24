import os
import secrets
import shutil
import subprocess

import pytest

from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob

from app.services.assessment_evidence import (
    seal_assessment_evidence,
    verify_assessment_manifest,
)
from app.services.scanner_runtime import ROOT

from app.services.assessment_orchestrator import (
    execute_source_assessment,
    SCANNER_ORDER,
)

from test_assessment_jobs import (
    lab,
    job_lab,
    approved_job_lab,
    submit,
)

from test_worker_claim import claim

from app.models.finding_candidate import (
    FindingImport,
    FindingCandidateRecord,
)

from app.models.finding_review import (
    FindingReview as PersistedFindingReview,
)


pytestmark = pytest.mark.skipif(
    os.environ.get("VAPT_RUN_SOURCE_INTEGRATION") != "1",
    reason="Requires all approved source scanner runtimes.",
)


@pytest.fixture
def repository(tmp_path):
    repo = tmp_path / "combined-synthetic-repository"
    repo.mkdir(mode=0o700)

    public = repo / "public"
    public.mkdir()

    (public / "index.php").write_text(
        '<?php\n'
        'header("Content-Type: application/json");\n'
        'echo json_encode(["status" => "ok"]);\n'
    )

    fixtures = ROOT / "06-tests/fixtures/trivy/positive"

    for name in ("package.json", "package-lock.json"):
        shutil.copyfile(fixtures / name, repo / name)

    marker = "ghp_VAPT" + secrets.token_hex(16)

    (repo / "sample.txt").write_text(
        'token = "' + marker + '"\n'
    )

    def git(*arguments):
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "-c", "core.hooksPath=/dev/null",
                "-c", "user.name=VAPT Test",
                "-c", "user.email=test@example.invalid",
                *arguments,
            ],
            check=True,
            capture_output=True,
            timeout=15,
        )

    git("init", "--quiet")
    git("add", "--", ".")
    git(
        "commit",
        "--quiet",
        "--no-gpg-sign",
        "-m",
        "Combined synthetic security fixture",
    )

    return repo


def test_combined_source_assessment(
    approved_job_lab,
    monkeypatch,
):
    lab, staged = approved_job_lab

    response = submit(approved_job_lab)

    assert response.status_code == 201, response.text

    job = response.json()["data"]

    ownership = claim(lab, job["id"])

    assert ownership is not None

    def session_factory():
        return Session(lab["engine"])

    execution = execute_source_assessment(
        session_factory,
        ownership,
        database_snapshot_id=os.environ[
            "VAPT_TRIVY_DB_SNAPSHOT"
        ],
    )

    assert execution.job_id == ownership.job_id

    assert execution.snapshot_id == ownership.snapshot_id

    assert tuple(
        item.scanner for item in execution.scans
    ) == SCANNER_ORDER

    scans = {
        item.scanner: item
        for item in execution.scans
    }

    assert scans["noir"].details["endpoint_count"] >= 1

    assert scans["opengrep"].details["scanned_file_count"] >= 1

    assert scans["trivy"].details["vulnerability_count"] >= 1

    assert scans["gitleaks"].details["finding_count"] >= 1

    assert execution.coverage_status in (
        "partial",
        "review_required",
    )

    with session_factory() as db:
        stored_job = db.get(
            AssessmentJob,
            ownership.job_id,
        )

        assert stored_job.status == "running"

    sealed = seal_assessment_evidence(
        session_factory,
        ownership,
        execution,
    )

    manifest = verify_assessment_manifest(
        execution.workspace,
        sealed.manifest_sha256,
    )

    assert sealed.artifact_count == 17
    assert len(manifest["scanners"]) == 4
    assert manifest["job_id"] == ownership.job_id

    assert sealed.manifest_file.stat().st_mode & 0o077 == 0

    print("[PASS] Combined evidence manifest sealed.")
    print("[PASS] All 17 artifacts verified.")
    print("Manifest SHA-256:", sealed.manifest_sha256)

    print("\\n=== Combined Assessment Results ===")

    for scanner in execution.scans:
        print(
            scanner.scanner,
            scanner.status,
            scanner.details,
        )

    print("\n[PASS] One source snapshot used by all four scanners.")
    print("[PASS] Required execution sequence verified.")
    print("[PASS] Combined artifact checksums verified.")
    print("[PASS] Assessment not prematurely finalized.")

    from sqlalchemy import select

    from app.models.audit_event import AuditEvent

    from app.services.worker_complete import (
        finalize_successful_job,
    )

    with session_factory() as db:
        completed = finalize_successful_job(
            db,
            ownership,
            sealed=sealed,
            processes_stopped=True,
        )

    assert completed.status == "completed"
    assert completed.evidence_artifact_count == 17
    assert completed.evidence_manifest_sha256 == (
        sealed.manifest_sha256
    )

    with session_factory() as db:
        stored_job = db.get(
            AssessmentJob,
            ownership.job_id,
        )

        assert stored_job.status == "completed"

        assert stored_job.evidence_manifest_sha256 == (
            sealed.manifest_sha256
        )

        assert stored_job.evidence_artifact_count == 17
        assert stored_job.coverage_status in (
            "partial",
            "review_required",
        )

        assert stored_job.claim_token_sha256 is None
        assert stored_job.lease_expires_at is None

        audit = db.scalar(
            select(AuditEvent).where(
                AuditEvent.event_type
                == "assessment_job.completed",
                AuditEvent.engagement_id
                == ownership.engagement_id,
            )
        )

        assert audit is not None

        assert audit.details["manifestSha256"] == (
            sealed.manifest_sha256
        )

    print("[PASS] Assessment completed successfully.")
    print("[PASS] Manifest checksum anchored in database.")
    print("[PASS] Completion audit event recorded.")
    print("[PASS] Worker lease released.")


    from app.services.finding_normalization import (
        normalize_completed_findings,
    )
    from app.services.assessment_evidence import EvidenceError
    from app.services.assessment_orchestrator import (
        AssessmentExecutionError,
    )
    from app.services.opengrep_adapter import (
        OpengrepExecutionError,
    )

    with session_factory() as normalization_db:
        normalized = normalize_completed_findings(
            normalization_db,
            ownership.job_id,
        )

    assert normalized.job_id == ownership.job_id
    assert normalized.snapshot_id == ownership.snapshot_id

    assert (
        normalized.manifest_sha256
        == sealed.manifest_sha256
    )

    assert normalized.raw_candidate_count >= len(
        normalized.candidates
    )

    assert all(
        item.review_status == "pending_review"
        for item in normalized.candidates
    )

    assert any(
        item.scanner == "trivy"
        and item.package == "lodash"
        for item in normalized.candidates
    )

    assert any(
        item.scanner == "gitleaks"
        for item in normalized.candidates
    )

    assert not any(
        item.scanner == "noir"
        for item in normalized.candidates
    )

    assert all(
        item.start_line is None
        and item.end_line is None
        for item in normalized.candidates
        if item.category == "dependency"
    )

    print("\\n=== Normalized Finding Candidates ===")

    for item in normalized.candidates:
        print(
            item.scanner,
            item.category,
            item.rule_id,
            item.file,
            item.severity,
            item.review_status,
        )

    print("Raw candidates:", normalized.raw_candidate_count)
    print("Unique candidates:", len(normalized.candidates))

    # Deliberately modify only the temporary test artifact.
    report_file = (
        sealed.manifest_file.parent
        / "results/trivy/trivy-results.json"
    )

    original_bytes = report_file.read_bytes()

    try:
        report_file.write_bytes(original_bytes + b" ")

        with session_factory() as tampered_db:
            with pytest.raises((
                EvidenceError,
                AssessmentExecutionError,
                OpengrepExecutionError,
            )):
                normalize_completed_findings(
                    tampered_db,
                    ownership.job_id,
                )
    finally:
        report_file.write_bytes(original_bytes)

    print("[PASS] Modified evidence rejected.")

    with session_factory() as restored_db:
        restored = normalize_completed_findings(
            restored_db,
            ownership.job_id,
        )

    assert restored == normalized

    print("[PASS] Restored evidence accepted.")
    print("[PASS] Deterministic candidate identities verified.")
    print("[PASS] Normalized findings verified.")

    from sqlalchemy import event as finding_sql_event
    from sqlalchemy import select as finding_select

    from app.models.audit_event import (
        AuditEvent as FindingImportAuditEvent,
    )
    from app.services.finding_ingestion import (
        ingest_completed_findings,
    )

    def reject_import_audit(session, context, instances):
        if any(
            isinstance(obj, FindingImportAuditEvent)
            and obj.event_type == "assessment_findings.imported"
            for obj in session.new
        ):
            raise RuntimeError("synthetic audit failure")

    with session_factory() as failing_db:
        finding_sql_event.listen(
            failing_db,
            "before_flush",
            reject_import_audit,
        )

        with pytest.raises(
            RuntimeError,
            match="synthetic audit failure",
        ):
            ingest_completed_findings(
                failing_db, ownership.job_id
            )

    with session_factory() as rollback_db:
        assert rollback_db.get(
            FindingImport,
            ownership.job_id,
        ) is None

        assert not rollback_db.scalars(
            finding_select(FindingCandidateRecord).where(
                FindingCandidateRecord.job_id == ownership.job_id
            )
        ).all()

    print("[PASS] Audit failure rolls back entire import.")

    with session_factory() as import_db:
        first = ingest_completed_findings(
            import_db, ownership.job_id
        )

    assert first.already_imported is False
    assert first.candidate_count == len(normalized.candidates)

    with session_factory() as duplicate_db:
        second = ingest_completed_findings(
            duplicate_db, ownership.job_id
        )

    assert second.already_imported is True
    assert second.imported_at == first.imported_at
    assert second.candidate_count == first.candidate_count

    with session_factory() as verification_db:
        receipt = verification_db.get(
            FindingImport,
            ownership.job_id,
        )

        rows = verification_db.scalars(
            finding_select(FindingCandidateRecord).where(
                FindingCandidateRecord.job_id == ownership.job_id
            )
        ).all()

        assert len(rows) == len(normalized.candidates)

        assert (
            receipt.manifest_sha256
            == normalized.manifest_sha256
        )

        assert (
            {row.fingerprint for row in rows}
            == {item.fingerprint for item in normalized.candidates}
        )

        events = verification_db.scalars(
            finding_select(FindingImportAuditEvent).where(
                FindingImportAuditEvent.event_type
                == "assessment_findings.imported",
                FindingImportAuditEvent.engagement_id
                == normalized.engagement_id,
            )
        ).all()

        matching = [
            item for item in events
            if item.details.get("jobId") == ownership.job_id
        ]

        assert len(matching) == 1

    print("[PASS] Finding records persisted.")
    print("[PASS] Duplicate import prevented.")
    print("[PASS] Import audit event verified.")
    print("Persisted candidates:", first.candidate_count)
    print("[PASS] Persistent finding ingestion verified.")

    from sqlalchemy import select as review_select
    from sqlalchemy import event as review_event

    from app.models.assessment_job import (
        AssessmentJob as ReviewAssessmentJob,
    )
    from app.models.engagement import (
        Engagement as ReviewEngagement,
    )
    from app.models.audit_event import (
        AuditEvent as ReviewAuditEvent,
    )
    from app.schemas.finding_review import (
        FindingReviewRequest,
    )
    from app.services.finding_review import (
        ReviewRejected,
        record_finding_review,
    )

    with session_factory() as review_setup:
        review_job = review_setup.get(
            ReviewAssessmentJob,
            ownership.job_id,
        )

        review_engagement = review_setup.get(
            ReviewEngagement,
            review_job.engagement_id,
        )

        review_candidate = review_setup.scalar(
            review_select(FindingCandidateRecord)
            .where(
                FindingCandidateRecord.job_id == ownership.job_id,
                FindingCandidateRecord.category == "dependency",
            )
            .limit(1)
        )

        assert review_candidate is not None

        reviewed_candidate_id = review_candidate.id
        review_engagement_id = review_engagement.id
        lead_id = review_engagement.lead_pentester_id
        developer_id = review_engagement.owner_developer_id
        original_severity = review_candidate.severity

    def submit_review(actor, revision, decision, severity=None):
        with session_factory() as review_db:
            return record_finding_review(
                review_db,
                engagement_id=review_engagement_id,
                candidate_id=reviewed_candidate_id,
                reviewer_id=actor,
                request=FindingReviewRequest(
                    expectedRevision=revision,
                    decision=decision,
                    severity=severity,
                    note="Synthetic integration review.",
                ),
            )

    with pytest.raises(
        ReviewRejected,
        match="REVIEW_ROLE_DENIED",
    ):
        submit_review(
            developer_id, 0, "confirmed", "high"
        )

    print("[PASS] Unauthorized developer review rejected.")

    def fail_review_audit(session, context, instances):
        if any(
            isinstance(obj, ReviewAuditEvent)
            and obj.event_type == "finding_review.recorded"
            for obj in session.new
        ):
            raise RuntimeError("synthetic review audit failure")

    with session_factory() as failing_review_db:
        review_event.listen(
            failing_review_db,
            "before_flush",
            fail_review_audit,
        )

        with pytest.raises(
            RuntimeError,
            match="synthetic review audit failure",
        ):
            record_finding_review(
                failing_review_db,
                engagement_id=review_engagement_id,
                candidate_id=reviewed_candidate_id,
                reviewer_id=lead_id,
                request=FindingReviewRequest(
                    expectedRevision=0,
                    decision="confirmed",
                    severity="high",
                    note="Synthetic rollback verification.",
                ),
            )

    with session_factory() as rollback_review_db:
        assert not rollback_review_db.scalars(
            review_select(PersistedFindingReview).where(
                PersistedFindingReview.candidate_id
                == reviewed_candidate_id
            )
        ).all()

    print("[PASS] Review audit failure rolls back decision.")

    confirmed = submit_review(
        lead_id, 0, "confirmed", "high"
    )

    assert confirmed.status == "confirmed"
    assert confirmed.revision == 1
    assert confirmed.assigned_developer_id == developer_id
    assert confirmed.validated_severity == "high"

    print("[PASS] Assigned pentester confirmed finding.")
    print("[PASS] Developer assignment verified.")

    with pytest.raises(
        ReviewRejected,
        match="STALE_REVIEW_REVISION",
    ):
        submit_review(lead_id, 0, "reopened")

    print("[PASS] Stale review revision rejected.")

    with pytest.raises(
        ReviewRejected,
        match="INVALID_REVIEW_TRANSITION",
    ):
        submit_review(lead_id, 1, "false_positive")

    print("[PASS] Direct decision overwrite rejected.")

    reopened = submit_review(
        lead_id, 1, "reopened"
    )

    assert reopened.status == "pending_review"
    assert reopened.revision == 2
    assert reopened.assigned_developer_id is None

    rejected = submit_review(
        lead_id, 2, "false_positive"
    )

    assert rejected.status == "false_positive"
    assert rejected.revision == 3
    assert rejected.validated_severity is None

    with session_factory() as history_db:
        history = history_db.scalars(
            review_select(PersistedFindingReview)
            .where(
                PersistedFindingReview.candidate_id
                == reviewed_candidate_id
            )
            .order_by(PersistedFindingReview.revision)
        ).all()

        assert [item.decision for item in history] == [
            "confirmed",
            "reopened",
            "false_positive",
        ]

        assert [item.revision for item in history] == [1, 2, 3]

        assert all(
            item.reviewer_id == lead_id
            for item in history
        )

        stored_candidate = history_db.get(
            FindingCandidateRecord,
            reviewed_candidate_id,
        )

        assert stored_candidate.severity == original_severity

        events = history_db.scalars(
            review_select(ReviewAuditEvent).where(
                ReviewAuditEvent.event_type
                == "finding_review.recorded",
                ReviewAuditEvent.engagement_id
                == review_engagement_id,
            )
        ).all()

        matching = [
            item for item in events
            if item.details.get("candidateId")
            == reviewed_candidate_id
        ]

        assert len(matching) == 3

    print("[PASS] Complete review history preserved.")
    print("[PASS] Original scanner candidate unchanged.")
    print("[PASS] Review audit history verified.")
    print("[PASS] Persistent review lifecycle verified.")

    from uuid import uuid4 as findings_uuid4

    from fastapi import HTTPException as FindingsHTTPException

    from sqlalchemy import select as findings_select

    from app.models.user import User as FindingsUser

    from app.api.findings import (
        list_findings,
        get_finding,
    )

    with session_factory() as findings_db:
        lead = findings_db.get(FindingsUser, lead_id)
        developer = findings_db.get(FindingsUser, developer_id)

        engagement = findings_db.get(
            ReviewEngagement,
            review_engagement_id,
        )

        approver = findings_db.get(
            FindingsUser,
            engagement.approver_id,
        )

        administrator = findings_db.scalar(
            findings_select(FindingsUser).where(
                FindingsUser.role == "administrator",
                FindingsUser.status == "active",
            )
        )

        def inventory(user, limit=50, offset=0, job_id=None):
            return list_findings(
                engagement_id=review_engagement_id,
                limit=limit,
                offset=offset,
                job_id=job_id,
                db=findings_db,
                auth=(None, user),
            )["data"]

        lead_inventory = inventory(lead)

        assert lead_inventory["total"] == len(
            normalized.candidates
        )

        assert len(lead_inventory["items"]) == len(
            normalized.candidates
        )

        assert inventory(approver)["total"] == (
            lead_inventory["total"]
        )

        assert administrator is not None

        assert inventory(administrator)["total"] == (
            lead_inventory["total"]
        )

        assert inventory(developer)["total"] == 0

        assert inventory(
            lead, job_id=ownership.job_id
        )["total"] == lead_inventory["total"]

        assert inventory(
            lead, job_id=findings_uuid4()
        )["total"] == 0

        first_page = inventory(
            lead, limit=1, offset=0
        )

        second_page = inventory(
            lead, limit=1, offset=1
        )

        assert first_page["total"] == lead_inventory["total"]
        assert len(first_page["items"]) == 1
        assert len(second_page["items"]) == 1

        assert (
            first_page["items"][0]["id"]
            != second_page["items"][0]["id"]
        )

        secret = next(
            item for item in lead_inventory["items"]
            if item["category"] == "secret"
        )

        forbidden_fields = {
            "secret",
            "Secret",
            "Match",
            "match",
            "rawSecret",
            "sourceContent",
        }

        assert not (
            forbidden_fields & set(secret)
        )

        with pytest.raises(FindingsHTTPException) as denied:
            get_finding(
                engagement_id=review_engagement_id,
                candidate_id=reviewed_candidate_id,
                db=findings_db,
                auth=(None, developer),
            )

        assert denied.value.status_code == 404

        with pytest.raises(FindingsHTTPException) as missing:
            get_finding(
                engagement_id=str(findings_uuid4()),
                candidate_id=reviewed_candidate_id,
                db=findings_db,
                auth=(None, lead),
            )

        assert missing.value.status_code == 404

        outsider = findings_db.scalar(
            findings_select(FindingsUser).where(
                FindingsUser.status == "active",
                FindingsUser.role.in_([
                    "pentester", "developer", "approver"
                ]),
                FindingsUser.id.not_in([
                    lead_id,
                    developer_id,
                    engagement.approver_id,
                ]),
            )
        )

        assert outsider is not None

        with pytest.raises(
            FindingsHTTPException
        ) as outsider_denied:
            inventory(outsider)

        assert outsider_denied.value.status_code == 404

    print("[PASS] Pentester inventory verified.")
    print("[PASS] Administrative and approver visibility verified.")
    print("[PASS] Pagination and job filtering verified.")
    print("[PASS] Unassigned user access denied.")
    print("[PASS] Developer cannot view rejected or pending findings.")
    print("[PASS] Raw secret fields excluded.")

    # Reopen and confirm the temporary reviewed finding.
    submit_review(lead_id, 3, "reopened")

    confirmed_again = submit_review(
        lead_id, 4, "confirmed", "medium"
    )

    assert confirmed_again.revision == 5

    with session_factory() as developer_db:
        developer = developer_db.get(
            FindingsUser, developer_id
        )

        result = list_findings(
            engagement_id=review_engagement_id,
            limit=50,
            offset=0,
            job_id=None,
            db=developer_db,
            auth=(None, developer),
        )["data"]

        assert result["total"] == 1

        item = result["items"][0]

        assert item["id"] == reviewed_candidate_id
        assert item["reviewStatus"] == "confirmed"
        assert item["validatedSeverity"] == "medium"
        assert item["candidateSeverity"] == original_severity
        assert item["assignedDeveloperId"] == developer_id

        detail = get_finding(
            engagement_id=review_engagement_id,
            candidate_id=reviewed_candidate_id,
            db=developer_db,
            auth=(None, developer),
        )["data"]

        assert detail["reviewNote"]
        assert detail["evidence"]["manifestSha256"] == (
            normalized.manifest_sha256
        )

    print("[PASS] Confirmed finding visible to assigned developer.")
    print("[PASS] Scanner severity and validated severity separated.")
    print("[PASS] Finding detail evidence binding verified.")
    print("[PASS] Findings inventory isolation verified.")

    import secrets as findings_secrets
    import time as findings_time

    from app.models.auth_session import AuthSession
    from app.api.auth import hash_session_token

    headers_by_role = {}

    with session_factory() as token_db:
        engagement = token_db.get(
            ReviewEngagement,
            review_engagement_id,
        )

        admin_user = token_db.scalar(
            findings_select(FindingsUser).where(
                FindingsUser.role == "administrator",
                FindingsUser.status == "active",
            )
        )

        other_pentester = token_db.scalar(
            findings_select(FindingsUser).where(
                FindingsUser.role == "pentester",
                FindingsUser.status == "active",
                FindingsUser.id != lead_id,
            )
        )

        assert admin_user is not None
        if other_pentester is None:
            other_pentester = token_db.scalar(
                findings_select(FindingsUser).where(
                    FindingsUser.status == "active",
                    FindingsUser.role.in_([
                        "developer",
                        "approver",
                    ]),
                    FindingsUser.id.not_in([
                        lead_id,
                        developer_id,
                        engagement.approver_id,
                    ]),
                )
            )

            assert other_pentester is not None

            # Temporary test database only.
            other_pentester.role = "pentester"
            token_db.flush()

        assert other_pentester.role == "pentester"
        assert other_pentester.id != lead_id

        print("[PASS] Synthetic unassigned pentester fixture prepared.")

        identities = {
            "pentester": lead_id,
            "developer": developer_id,
            "approver": engagement.approver_id,
            "administrator": admin_user.id,
            "outsider": other_pentester.id,
            "expired": lead_id,
        }

        now = int(findings_time.time())

        for role, user_id in identities.items():
            token = findings_secrets.token_urlsafe(32)

            values = {
                "user_id": user_id,
                "token_hash": hash_session_token(token),
                "expires_at": (
                    now - 1 if role == "expired" else now + 300
                ),
            }

            columns = AuthSession.__table__.columns

            if "created_at" in columns:
                values["created_at"] = now - 60

            if "id" in columns:
                values["id"] = str(findings_uuid4())

            token_db.add(AuthSession(**values))

            headers_by_role[role] = {
                "Authorization": "Bearer " + token
            }

        token_db.commit()

    client = lab["client"]

    from app.api.auth import (
        get_auth_context as real_findings_auth,
        bearer as real_findings_bearer,
    )
    from app.database.session import (
        get_db as real_findings_db,
    )

    # Confirm the generated token exists in the test database.
    with session_factory() as proof_db:
        raw_token = headers_by_role["pentester"][
            "Authorization"
        ].removeprefix("Bearer ")

        stored_session = proof_db.scalar(
            findings_select(AuthSession).where(
                AuthSession.token_hash
                == hash_session_token(raw_token),
                AuthSession.expires_at > int(findings_time.time()),
                AuthSession.user_id == lead_id,
            )
        )

        assert stored_session is not None

    print("[PASS] Valid token exists in isolated test database.")

    def isolated_findings_http_db():
        with session_factory() as session:
            yield session

    overrides = client.app.dependency_overrides

    print(
        "Simulated authentication override present:",
        real_findings_auth in overrides,
    )

    monkeypatch.delitem(
        overrides,
        real_findings_auth,
        raising=False,
    )

    monkeypatch.delitem(
        overrides,
        real_findings_bearer,
        raising=False,
    )

    monkeypatch.setitem(
        overrides,
        real_findings_db,
        isolated_findings_http_db,
    )

    print("[PASS] Real HTTP authentication dependency enabled.")

    base = (
        f"/api/v1/engagements/{review_engagement_id}"
        "/findings"
    )

    detail_url = f"{base}/{reviewed_candidate_id}"
    review_url = f"{detail_url}/reviews"

    assert client.get(base).status_code == 401

    assert client.get(
        base,
        headers=headers_by_role["expired"],
    ).status_code == 401

    assert client.get(
        base,
        headers={"Authorization": "Bearer invalid"},
    ).status_code == 401

    response = client.get(
        base,
        headers=headers_by_role["pentester"],
    )

    assert response.status_code == 200
    assert response.json()["data"]["total"] == len(
        normalized.candidates
    )

    assert client.get(
        base,
        headers=headers_by_role["outsider"],
    ).status_code == 404

    developer_response = client.get(
        base,
        headers=headers_by_role["developer"],
    )

    assert developer_response.status_code == 200
    assert developer_response.json()["data"]["total"] == 1

    payload = {
        "expectedRevision": 5,
        "decision": "reopened",
        "note": "Synthetic HTTP review verification.",
    }

    for role in (
        "administrator",
        "developer",
        "approver",
    ):
        response = client.post(
            review_url,
            json=payload,
            headers=headers_by_role[role],
        )

        assert response.status_code == 403

    assert client.post(
        review_url,
        json=payload,
        headers=headers_by_role["outsider"],
    ).status_code == 404

    assert client.post(
        review_url,
        json={
            **payload,
            "reviewerId": developer_id,
        },
        headers=headers_by_role["pentester"],
    ).status_code == 422

    assert client.post(
        review_url,
        json={
            **payload,
            "expectedRevision": 4,
        },
        headers=headers_by_role["pentester"],
    ).status_code == 409

    response = client.post(
        review_url,
        json=payload,
        headers=headers_by_role["pentester"],
    )

    assert response.status_code == 201, response.text

    reopened = response.json()["data"]

    assert reopened["reviewRevision"] == 6
    assert reopened["reviewStatus"] == "pending_review"
    assert reopened["reviewerId"] == lead_id

    assert client.get(
        detail_url,
        headers=headers_by_role["developer"],
    ).status_code == 404

    response = client.post(
        review_url,
        json={
            "expectedRevision": 6,
            "decision": "confirmed",
            "severity": "medium",
            "note": "Synthetic confirmation through HTTP.",
        },
        headers=headers_by_role["pentester"],
    )

    assert response.status_code == 201, response.text

    confirmed = response.json()["data"]

    assert confirmed["reviewRevision"] == 7
    assert confirmed["reviewStatus"] == "confirmed"
    assert confirmed["reviewerId"] == lead_id
    assert confirmed["assignedDeveloperId"] == developer_id

    assert client.get(
        detail_url,
        headers=headers_by_role["developer"],
    ).status_code == 200

    print("[PASS] Missing and invalid tokens rejected.")
    print("[PASS] Expired token rejected.")
    print("[PASS] Cross-engagement access rejected.")
    print("[PASS] Unauthorized review roles rejected.")
    print("[PASS] Reviewer identity spoofing rejected.")
    print("[PASS] Stale HTTP review revision rejected.")
    print("[PASS] Authorized HTTP review completed.")
    print("[PASS] Developer visibility updated after review.")
    print("[PASS] Authenticated findings HTTP API verified.")

    from app.services.endpoint_inventory import (
        normalize_completed_endpoint_inventory,
    )

    with session_factory() as endpoint_db:
        inventory = normalize_completed_endpoint_inventory(
            endpoint_db,
            ownership.job_id,
        )

    assert inventory.job_id == ownership.job_id

    assert inventory.snapshot_id == ownership.snapshot_id

    assert inventory.manifest_sha256 == sealed.manifest_sha256

    print("\\n=== Verified Discovered Endpoints ===")

    for discovered in inventory.routes.endpoints:
        print(
            discovered.method,
            discovered.route,
            discovered.source_files,
        )

    assert len(inventory.routes.endpoints) >= 1

    endpoint_url = (
        f"/api/v1/engagements/{review_engagement_id}"
        f"/assessment-jobs/{ownership.job_id}/endpoints"
    )

    response = client.get(
        endpoint_url,
        headers=headers_by_role["pentester"],
    )

    assert response.status_code == 200, response.text

    data = response.json()["data"]

    assert data["manifestSha256"] == sealed.manifest_sha256
    assert data["total"] == len(inventory.routes.endpoints)

    assert client.get(endpoint_url).status_code == 401

    assert client.get(
        endpoint_url,
        headers=headers_by_role["outsider"],
    ).status_code == 404

    assert client.get(
        endpoint_url,
        headers=headers_by_role["developer"],
    ).status_code == 403

    for role in ("administrator", "approver"):
        assert client.get(
            endpoint_url,
            headers=headers_by_role[role],
        ).status_code == 200

    association_response = client.get(
        detail_url + "/endpoints",
        headers=headers_by_role["developer"],
    )

    assert association_response.status_code == 200

    association = association_response.json()["data"]

    # The reviewed candidate is a dependency finding.
    assert association["associationType"] == "not_applicable"
    assert association["items"] == []

    noir_report = (
        sealed.manifest_file.parent
        / "results/noir/noir-results.json"
    )

    original_noir_bytes = noir_report.read_bytes()

    try:
        noir_report.write_bytes(original_noir_bytes + b" ")

        response = client.get(
            endpoint_url,
            headers=headers_by_role["pentester"],
        )

        assert response.status_code == 409
    finally:
        noir_report.write_bytes(original_noir_bytes)

    assert client.get(
        endpoint_url,
        headers=headers_by_role["pentester"],
    ).status_code == 200

    print("[PASS] Actual Noir evidence normalized.")
    print("[PASS] Endpoint inventory role restrictions verified.")
    print("[PASS] No fabricated dependency endpoint associations.")
    print("[PASS] Modified endpoint evidence rejected.")
    print("[PASS] Verified endpoint inventory HTTP API completed.")


@pytest.mark.skipif(
    os.environ.get("VAPT_RUN_WORKER_INTEGRATION") != "1",
    reason="Real dedicated worker integration is opt-in.",
)
def test_dedicated_worker_pipeline(
    approved_job_lab,
    tmp_path,
):
    import json
    import sqlite3
    import subprocess
    import sys

    from pathlib import Path

    from sqlalchemy import create_engine, select
    from sqlalchemy.engine import URL

    from app.models.assessment_job import AssessmentJob
    from app.models.audit_event import AuditEvent
    from app.models.finding_candidate import (
        FindingImport,
        FindingCandidateRecord,
    )
    from app.services import snapshot_storage as storage
    from app.services.assessment_evidence import (
        verify_assessment_manifest,
    )

    lab, staged = approved_job_lab

    response = submit(approved_job_lab)

    assert response.status_code == 201, response.text

    job_id = response.json()["data"]["id"]

    # The dedicated child process needs a file-backed database.
    # Copy the temporary in-memory fixture, not the real database.
    root = tmp_path.resolve()

    database = root / "worker-integration.sqlite3"

    database.touch(mode=0o600, exist_ok=False)

    data_root = storage.DATA_ROOT.resolve()

    assert data_root.is_relative_to(root)
    assert storage.INTAKE.resolve().is_relative_to(data_root)
    assert storage.STORE.resolve().is_relative_to(data_root)

    source_connection = lab["engine"].raw_connection()

    destination = sqlite3.connect(str(database))

    try:
        source_connection.driver_connection.backup(
            destination
        )
    finally:
        destination.close()
        source_connection.close()

    worker_code = """
import json
import os
import sys

from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from app.services import snapshot_storage as storage

os.umask(0o077)

database = Path(sys.argv[1]).resolve()
root = database.parent

storage.DATA_ROOT = Path(sys.argv[2]).resolve()
storage.INTAKE = Path(sys.argv[3]).resolve()
storage.STORE = Path(sys.argv[4]).resolve()

assert storage.DATA_ROOT.is_relative_to(root)
assert storage.INTAKE.is_relative_to(storage.DATA_ROOT)
assert storage.STORE.is_relative_to(storage.DATA_ROOT)

job_id = sys.argv[5]
snapshot_id = sys.argv[6]

from app.services.worker_process_guard import (
    activate_process_guard,
)
from app.services.worker_loop import run_worker_loop

engine = create_engine(
    URL.create("sqlite", database=str(database)),
    connect_args={"timeout": 5},
)

@event.listens_for(engine, "connect")
def configure_sqlite(connection, record):
    connection.execute("PRAGMA foreign_keys=ON")

factory = sessionmaker(
    bind=engine,
    expire_on_commit=False,
)

guard = activate_process_guard()

try:
    results = []

    loop_result = run_worker_loop(
        factory,
        worker_id=str(uuid4()),
        database_snapshot_id=snapshot_id,
        stop_requested=lambda: False,
        on_result=results.append,
        max_jobs=1,
    )

    assert loop_result.status == "bounded"
    assert loop_result.jobs_processed == 1
    assert len(results) == 1

    result = results[0]
    assert result.job_id == job_id

    assert guard.is_quiescent()

    print(json.dumps(asdict(result)))

    if result.outcome != "completed":
        raise SystemExit(1)

finally:
    guard.terminate_and_confirm()
    engine.dispose()
"""

    worker = subprocess.run(
        [
            sys.executable,
            "-c",
            worker_code,
            str(database),
            str(data_root),
            str(storage.INTAKE),
            str(storage.STORE),
            job_id,
            os.environ["VAPT_TRIVY_DB_SNAPSHOT"],
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=180,
    )

    print("\n=== Dedicated Worker Output ===")
    print(worker.stdout)

    assert worker.returncode == 0, (
        worker.stdout + worker.stderr
    )

    result = json.loads(
        worker.stdout.strip().splitlines()[-1]
    )

    assert result["outcome"] == "completed"
    assert result["job_id"] == job_id
    assert result["job_status"] == "completed"
    assert result["candidate_count"] >= 1

    isolated_engine = create_engine(
        URL.create(
            "sqlite",
            database=str(database),
        )
    )

    try:
        with Session(isolated_engine) as db:
            job = db.get(AssessmentJob, job_id)

            assert job.status == "completed"
            assert job.claim_token_sha256 is None
            assert job.lease_expires_at is None
            assert job.evidence_artifact_count == 17

            receipt = db.get(FindingImport, job_id)

            assert receipt is not None
            assert receipt.manifest_sha256 == (
                job.evidence_manifest_sha256
            )

            candidates = db.scalars(
                select(FindingCandidateRecord).where(
                    FindingCandidateRecord.job_id == job_id
                )
            ).all()

            assert len(candidates) == receipt.candidate_count

            assert len(candidates) == result["candidate_count"]

            workspace = (
                storage.DATA_ROOT
                / "assessment-workspaces"
                / job_id
            )

            manifest = verify_assessment_manifest(
                workspace,
                job.evidence_manifest_sha256,
            )

            assert len(manifest["scanners"]) == 4
            assert len(manifest["artifacts"]) == 17

            events = db.scalars(
                select(AuditEvent).where(
                    AuditEvent.engagement_id
                    == job.engagement_id
                )
            ).all()

            recorded_events = [
                item.event_type
                for item in events
                if item.details.get("jobId") == job_id
            ]

            assert recorded_events.count(
                "assessment_job.completed"
            ) == 1

            assert recorded_events.count(
                "assessment_findings.imported"
            ) == 1

    finally:
        isolated_engine.dispose()

    with Session(lab["engine"]) as original_db:
        original = original_db.get(
            AssessmentJob, job_id
        )

        assert original.status == "queued"

    print("[PASS] Dedicated worker claimed queued assessment.")
    print("[PASS] Four real scanners executed automatically.")
    print("[PASS] Worker subprocess termination confirmed.")
    print("[PASS] Evidence sealed and assessment completed.")
    print("[PASS] Finding ingestion completed automatically.")
    print("[PASS] Worker lease released.")
    print("[PASS] Original test database remained unchanged.")
    print("Persisted candidates:", result["candidate_count"])
    print("[PASS] Dedicated automated worker verified.")
