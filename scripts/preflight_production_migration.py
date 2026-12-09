"""Read-only production target and Alembic revision preflight."""

import argparse
import asyncio
from typing import cast

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_engine_from_config
from sqlalchemy.pool import NullPool

from loanlens.config import get_settings
from loanlens.db.production_migration_guard import (
    RECOVERY_HEAD,
    MigrationMode,
    require_migration_context,
    validate_revision_state,
)


def known_revision_ids() -> set[str]:
    script = ScriptDirectory.from_config(Config("alembic.ini"))
    heads = script.get_heads()
    if len(heads) != 1 or heads[0] != RECOVERY_HEAD:
        raise RuntimeError("The checked-out Alembic graph is not the expected recovery graph.")
    return {revision.revision for revision in script.walk_revisions()}


async def preflight(mode: MigrationMode) -> None:
    expected_branch_id = require_migration_context(mode)
    settings = get_settings()
    engine = async_engine_from_config(
        {"sqlalchemy.url": settings.database_url},
        prefix="sqlalchemy.",
        poolclass=NullPool,
    )
    try:
        async with engine.connect() as connection:
            branch_id, read_only = (
                await connection.execute(
                    text(
                        "SELECT current_setting('neon.branch_id', true), "
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            if branch_id != expected_branch_id:
                raise RuntimeError(
                    "Database Neon branch ID did not match the configured production target."
                )
            if read_only != "off":
                raise RuntimeError("Production database connection is read-only.")

            revisions = (
                (await connection.execute(text("SELECT version_num FROM alembic_version")))
                .scalars()
                .all()
            )
            revision = validate_revision_state(
                revisions,
                mode,
                known_revision_ids(),
            )

        print("Production migration preflight passed.")
        print("Verified Neon branch: " + branch_id)
        print("Verified Alembic revision: " + revision)
        print("Preflight mode: " + mode)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("standard", "recovery"), required=True)
    args = parser.parse_args()
    asyncio.run(preflight(cast(MigrationMode, args.mode)))


if __name__ == "__main__":
    main()
