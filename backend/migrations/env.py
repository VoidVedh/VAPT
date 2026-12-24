from alembic import context

from app.database.session import Base, engine, DATABASE_URL
from app.models.user import User
from app.models.auth_session import AuthSession

from app.models.engagement import Engagement, ScopeApproval

import app.models.audit_event

import app.models.source_snapshot

import app.models.assessment_job

from app.models import finding_candidate
from app.models import finding_review
from app.models import finding_remediation
from app.models import finding_retest

target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
