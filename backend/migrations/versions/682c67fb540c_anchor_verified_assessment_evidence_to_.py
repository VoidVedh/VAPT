"""anchor verified assessment evidence to completed jobs

Revision ID: 682c67fb540c
Revises: 3f73a58ea72d
Create Date: 2026-12-23 15:46:55.695991

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '682c67fb540c'
down_revision: Union[str, Sequence[str], None] = '3f73a58ea72d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()

    completed = connection.execute(
        sa.text(
            "SELECT count(*) FROM assessment_jobs "
            "WHERE status = 'completed'"
        )
    ).scalar_one()

    if completed:
        raise RuntimeError(
            "Existing completed jobs require evidence review."
        )

    with op.batch_alter_table(
        "assessment_jobs", schema=None
    ) as batch_op:
        batch_op.add_column(
            sa.Column(
                "evidence_manifest_sha256",
                sa.String(length=64),
                nullable=True,
            )
        )

        batch_op.add_column(
            sa.Column(
                "evidence_artifact_count",
                sa.BigInteger(),
                nullable=True,
            )
        )

        batch_op.add_column(
            sa.Column(
                "coverage_status",
                sa.String(length=24),
                nullable=True,
            )
        )

        batch_op.create_check_constraint(
            "ck_job_completion_evidence",
            "(status = 'completed' AND evidence_manifest_sha256 IS NOT NULL AND length(evidence_manifest_sha256) = 64 AND evidence_artifact_count IS NOT NULL AND evidence_artifact_count > 0 AND coverage_status IS NOT NULL AND coverage_status IN ('partial', 'review_required')) OR (status <> 'completed' AND evidence_manifest_sha256 IS NULL AND evidence_artifact_count IS NULL AND coverage_status IS NULL)",
        )


def downgrade() -> None:
    connection = op.get_bind()

    completed = connection.execute(
        sa.text(
            "SELECT count(*) FROM assessment_jobs "
            "WHERE status = 'completed'"
        )
    ).scalar_one()

    if completed:
        raise RuntimeError(
            "Downgrade would remove completed assessment evidence."
        )

    with op.batch_alter_table(
        "assessment_jobs", schema=None
    ) as batch_op:
        batch_op.drop_constraint(
            "ck_job_completion_evidence",
            type_="check",
        )

        batch_op.drop_column("coverage_status")
        batch_op.drop_column("evidence_artifact_count")
        batch_op.drop_column("evidence_manifest_sha256")
