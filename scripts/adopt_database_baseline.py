"""Adopt a verified production schema baseline for the one-time recovery."""

import asyncio
import re

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_engine_from_config
from sqlalchemy.pool import NullPool

from loanlens.config import get_settings
from loanlens.db.models import Base
from loanlens.db.production_migration_guard import (
    INITIAL_MISSING_REVISION,
    KNOWN_BASELINE,
    RECOVERY_HEAD,
    require_migration_context,
    validate_revision_state,
)


def require_authorized_invocation() -> str:
    return require_migration_context("recovery")


async def adopt_baseline(expected_branch_id: str) -> None:
    settings = get_settings()
    config = {
        "sqlalchemy.url": settings.database_url,
    }
    engine = async_engine_from_config(
        config,
        prefix="sqlalchemy.",
        poolclass=NullPool,
    )
    try:
        async with engine.begin() as connection:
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
                    "Database Neon branch ID did not match the explicitly supplied target."
                )
            if read_only != "off":
                raise RuntimeError("Database connection is read-only.")

            revisions = (
                (
                    await connection.execute(
                        text("SELECT version_num FROM alembic_version FOR UPDATE")
                    )
                )
                .scalars()
                .all()
            )
            revision_before = validate_revision_state(
                revisions,
                "recovery",
                {INITIAL_MISSING_REVISION, KNOWN_BASELINE, RECOVERY_HEAD},
            )

            extension = (
                await connection.execute(
                    text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
                )
            ).scalar_one_or_none()
            if extension is None:
                raise RuntimeError("The PostgreSQL vector extension is not installed.")

            embedding_column = (
                await connection.execute(
                    text(
                        """
                        SELECT format_type(att.atttypid, att.atttypmod),
                               NOT att.attnotnull
                        FROM pg_attribute AS att
                        WHERE att.attrelid = to_regclass('public.chunks')
                          AND att.attname = 'embedding'
                          AND NOT att.attisdropped
                        """
                    )
                )
            ).one_or_none()
            if embedding_column != ("vector(768)", True):
                raise RuntimeError(
                    "chunks.embedding does not match the expected nullable vector(768) schema."
                )

            index_definition = (
                await connection.execute(
                    text(
                        """
                        SELECT indexdef
                        FROM pg_indexes
                        WHERE schemaname = 'public'
                          AND tablename = 'chunks'
                          AND indexname = 'ix_chunks_embedding_hnsw'
                        """
                    )
                )
            ).scalar_one_or_none()
            if index_definition is None:
                raise RuntimeError("The expected chunk embedding HNSW index is missing.")
            normalized_index = re.sub(r"\s+", " ", index_definition).lower()
            expected_index_fragments = (
                "using hnsw (embedding vector_cosine_ops)",
                "m='16'",
                "ef_construction='64'",
            )
            if not all(fragment in normalized_index for fragment in expected_index_fragments):
                raise RuntimeError(
                    "The chunk embedding HNSW index does not match the expected definition."
                )

            diffs = await connection.run_sync(
                lambda sync_connection: compare_metadata(
                    MigrationContext.configure(
                        sync_connection,
                        opts={"compare_type": True, "compare_server_default": True},
                    ),
                    Base.metadata,
                )
            )
            if diffs:
                raise RuntimeError(
                    "Production schema differs from ORM metadata; baseline adoption was aborted: "
                    + repr(diffs)
                )

            chunk_rows, vectors = (
                await connection.execute(
                    text(
                        """
                        SELECT count(*), count(*) FILTER (WHERE embedding IS NOT NULL)
                        FROM public.chunks
                        """
                    )
                )
            ).one()

            if revision_before == INITIAL_MISSING_REVISION:
                result = await connection.execute(
                    text(
                        """
                        UPDATE alembic_version
                        SET version_num = :baseline
                        WHERE version_num = :missing
                        """
                    ),
                    {
                        "baseline": KNOWN_BASELINE,
                        "missing": INITIAL_MISSING_REVISION,
                    },
                )
                if result.rowcount != 1:
                    raise RuntimeError(
                        "The guarded baseline update did not affect exactly one Alembic row."
                    )

        print("Verified Neon branch: " + branch_id)
        print("Alembic revision before recovery: " + revision_before)
        revision_after = (
            KNOWN_BASELINE if revision_before == INITIAL_MISSING_REVISION else revision_before
        )
        print("Alembic revision after preflight: " + revision_after)
        print("Chunk rows preserved: " + str(chunk_rows))
        print("Non-null vectors preserved: " + str(vectors))
    finally:
        await engine.dispose()


def main() -> None:
    expected_branch_id = require_authorized_invocation()
    asyncio.run(adopt_baseline(expected_branch_id))


if __name__ == "__main__":
    main()
