from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class FindingImport(Base):
    __tablename__ = "finding_imports"

    job_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessment_jobs.id"),
        primary_key=True,
    )

    manifest_sha256: Mapped[str] = mapped_column(
        String(64), nullable=False
    )

    normalization_version: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    raw_candidate_count: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    candidate_count: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    imported_at: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "length(manifest_sha256) = 64",
            name="ck_finding_import_manifest_hash",
        ),
        CheckConstraint(
            "normalization_version >= 1",
            name="ck_finding_import_version",
        ),
        CheckConstraint(
            "candidate_count >= 0 AND "
            "raw_candidate_count >= candidate_count",
            name="ck_finding_import_counts",
        ),
        CheckConstraint(
            "imported_at > 0",
            name="ck_finding_import_time",
        ),
    )


class FindingCandidateRecord(Base):
    __tablename__ = "finding_candidates"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    job_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("finding_imports.job_id"),
        nullable=False,
    )

    fingerprint: Mapped[str] = mapped_column(
        String(64), nullable=False
    )

    scanner: Mapped[str] = mapped_column(
        String(16), nullable=False
    )

    category: Mapped[str] = mapped_column(
        String(16), nullable=False
    )

    rule_id: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    file: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    start_line: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    end_line: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    severity: Mapped[str] = mapped_column(
        String(16), nullable=False
    )

    scanner_severity: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )

    ecosystem: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    package: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    installed_version: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    fixed_version: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    evidence_file: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    evidence_sha256: Mapped[str] = mapped_column(
        String(64), nullable=False
    )

    remediation: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "job_id",
            "fingerprint",
            name="uq_candidate_job_fingerprint",
        ),

        Index(
            "ix_finding_candidates_job_category",
            "job_id",
            "category",
        ),

        CheckConstraint(
            "length(fingerprint) = 64",
            name="ck_candidate_fingerprint",
        ),

        CheckConstraint(
            "length(evidence_sha256) = 64",
            name="ck_candidate_evidence_hash",
        ),

        CheckConstraint(
            "length(rule_id) > 0 AND "
            "length(file) > 0 AND "
            "length(remediation) > 0",
            name="ck_candidate_required_text",
        ),

        CheckConstraint(
            """
            (
                category = 'dependency'
                AND start_line IS NULL
                AND end_line IS NULL
            )
            OR
            (
                category IN ('sast', 'secret')
                AND start_line IS NOT NULL
                AND end_line IS NOT NULL
                AND start_line >= 1
                AND end_line >= start_line
            )
            """,
            name="ck_candidate_source_location",
        ),

        CheckConstraint(
            """
            (
                scanner = 'opengrep'
                AND category = 'sast'
                AND severity = 'unrated'
                AND scanner_severity IS NOT NULL
                AND ecosystem IS NULL
                AND package IS NULL
                AND installed_version IS NULL
                AND fixed_version IS NULL
                AND evidence_file =
                    'results/opengrep/opengrep-results.json'
            )
            OR
            (
                scanner = 'trivy'
                AND category = 'dependency'
                AND severity IN (
                    'critical', 'high', 'medium',
                    'low', 'unknown'
                )
                AND scanner_severity IS NOT NULL
                AND ecosystem IS NOT NULL
                AND package IS NOT NULL
                AND installed_version IS NOT NULL
                AND evidence_file =
                    'results/trivy/trivy-results.json'
            )
            OR
            (
                scanner = 'gitleaks'
                AND category = 'secret'
                AND severity = 'unrated'
                AND scanner_severity IS NULL
                AND ecosystem IS NULL
                AND package IS NULL
                AND installed_version IS NULL
                AND fixed_version IS NULL
                AND evidence_file =
                    'results/gitleaks/gitleaks-results.json'
            )
            """,
            name="ck_candidate_scanner_contract",
        ),
    )
