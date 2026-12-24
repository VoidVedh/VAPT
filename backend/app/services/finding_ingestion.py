import time

from dataclasses import dataclass

from sqlalchemy import select, update

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.finding_candidate import (
    FindingImport,
    FindingCandidateRecord,
)
from app.services.finding_normalization import (
    normalize_completed_findings,
)


NORMALIZATION_VERSION = 1

CANDIDATE_FIELDS = (
    "fingerprint",
    "scanner",
    "category",
    "rule_id",
    "file",
    "start_line",
    "end_line",
    "severity",
    "scanner_severity",
    "ecosystem",
    "package",
    "installed_version",
    "fixed_version",
    "evidence_file",
    "evidence_sha256",
    "remediation",
)


class FindingImportRejected(Exception):
    pass


@dataclass(frozen=True, slots=True)
class FindingImportResult:
    job_id: str
    manifest_sha256: str
    candidate_count: int
    raw_candidate_count: int
    imported_at: int
    already_imported: bool


def candidate_values(candidate):
    return {
        name: getattr(candidate, name)
        for name in CANDIDATE_FIELDS
    }


def import_result(receipt, *, already_imported):
    return FindingImportResult(
        job_id=receipt.job_id,
        manifest_sha256=receipt.manifest_sha256,
        candidate_count=receipt.candidate_count,
        raw_candidate_count=receipt.raw_candidate_count,
        imported_at=receipt.imported_at,
        already_imported=already_imported,
    )


def verify_existing_import(db, receipt, normalized):
    if (
        receipt.manifest_sha256 != normalized.manifest_sha256
        or receipt.normalization_version != NORMALIZATION_VERSION
        or receipt.raw_candidate_count
        != normalized.raw_candidate_count
        or receipt.candidate_count
        != len(normalized.candidates)
    ):
        raise FindingImportRejected(
            "Existing import receipt does not match evidence."
        )

    records = db.scalars(
        select(FindingCandidateRecord).where(
            FindingCandidateRecord.job_id == normalized.job_id
        )
    ).all()

    stored = {
        record.fingerprint: candidate_values(record)
        for record in records
    }

    expected = {
        candidate.fingerprint: candidate_values(candidate)
        for candidate in normalized.candidates
    }

    if stored != expected or len(records) != len(expected):
        raise FindingImportRejected(
            "Stored candidates do not match verified evidence."
        )


def ingest_completed_findings(db, job_id):
    if db.in_transaction():
        raise FindingImportRejected(
            "Finding ingestion requires a fresh session."
        )

    try:
        # Always derive candidates from verified evidence.
        normalized = normalize_completed_findings(
            db, job_id
        )

        # Release the read transaction before acquiring
        # the database write lock.
        db.rollback()

        # Serialize concurrent imports for the same job.
        locked = db.execute(
            update(AssessmentJob)
            .where(
                AssessmentJob.id == normalized.job_id,
                AssessmentJob.status == "completed",
                AssessmentJob.mode == "web_source",
                AssessmentJob.engagement_id
                == normalized.engagement_id,
                AssessmentJob.snapshot_id
                == normalized.snapshot_id,
                AssessmentJob.evidence_manifest_sha256
                == normalized.manifest_sha256,
                AssessmentJob.coverage_status
                == normalized.coverage_status,
            )
            .values(status=AssessmentJob.status)
        )

        if locked.rowcount != 1:
            raise FindingImportRejected(
                "Assessment identity changed before import."
            )

        job = db.get(
            AssessmentJob,
            normalized.job_id,
        )

        existing = db.get(
            FindingImport,
            normalized.job_id,
        )

        if existing is not None:
            verify_existing_import(
                db,
                existing,
                normalized,
            )

            result = import_result(
                existing,
                already_imported=True,
            )

            db.rollback()

            return result

        now = int(time.time())

        receipt = FindingImport(
            job_id=normalized.job_id,
            manifest_sha256=normalized.manifest_sha256,
            normalization_version=NORMALIZATION_VERSION,
            raw_candidate_count=normalized.raw_candidate_count,
            candidate_count=len(normalized.candidates),
            imported_at=now,
        )

        db.add(receipt)
        db.flush()

        for candidate in normalized.candidates:
            if candidate.review_status != "pending_review":
                raise FindingImportRejected(
                    "Invalid initial finding review state."
                )

            db.add(FindingCandidateRecord(
                job_id=normalized.job_id,
                **candidate_values(candidate),
            ))

        db.flush()

        db.add(AuditEvent(
            event_type="assessment_findings.imported",
            actor_id="vapt-finding-ingestion",
            actor_role="system",
            engagement_id=job.engagement_id,
            scope_digest=job.scope_digest,
            created_at=now,
            details={
                "jobId": job.id,
                "snapshotId": job.snapshot_id,
                "manifestSha256":
                    normalized.manifest_sha256,
                "normalizationVersion":
                    NORMALIZATION_VERSION,
                "rawCandidateCount":
                    normalized.raw_candidate_count,
                "candidateCount":
                    len(normalized.candidates),
            },
        ))

        result = import_result(
            receipt,
            already_imported=False,
        )

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise
