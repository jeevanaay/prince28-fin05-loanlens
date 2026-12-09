"""Reconcile the observed chunk embedding schema.

Revision ID: 33ec77a979cc
Revises: 6878995c625f
Create Date: 2026-12-09 15:44:02.895870

This is a new schema reconciliation revision, not a reconstruction of the
unavailable 1b6a7ac4af1c migration.
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "33ec77a979cc"
down_revision: str | Sequence[str] | None = "6878995c625f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(
        r"""
        DO $loanlens$
        DECLARE
            column_type text;
            column_nullable boolean;
            index_definition text;
            normalized_index text;
            conflicting_index text;
        BEGIN
            SELECT format_type(att.atttypid, att.atttypmod),
                   NOT att.attnotnull
            INTO column_type, column_nullable
            FROM pg_attribute AS att
            WHERE att.attrelid = to_regclass('public.chunks')
              AND att.attname = 'embedding'
              AND NOT att.attisdropped;

            IF NOT FOUND THEN
                EXECUTE 'ALTER TABLE public.chunks ADD COLUMN embedding vector(768)';
            ELSIF column_type <> 'vector(768)' OR NOT column_nullable THEN
                RAISE EXCEPTION
                    'chunks.embedding must be a nullable vector(768), found %',
                    column_type;
            END IF;

            SELECT indexdef
            INTO index_definition
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND tablename = 'chunks'
              AND indexname = 'ix_chunks_embedding_hnsw';

            IF NOT FOUND THEN
                SELECT indexname
                INTO conflicting_index
                FROM pg_indexes
                WHERE schemaname = 'public'
                  AND tablename = 'chunks'
                  AND indexdef ILIKE '%embedding%'
                LIMIT 1;

                IF FOUND THEN
                    RAISE EXCEPTION
                        'unexpected chunks embedding index name: %',
                        conflicting_index;
                END IF;

                EXECUTE
                    'CREATE INDEX ix_chunks_embedding_hnsw '
                    || 'ON public.chunks USING hnsw '
                    || '(embedding vector_cosine_ops) '
                    || 'WITH (m=''16'', ef_construction=''64'')';
            ELSE
                normalized_index := lower(
                    regexp_replace(index_definition, E'\\s+', ' ', 'g')
                );
                IF position(
                    'using hnsw (embedding vector_cosine_ops)'
                    IN normalized_index
                ) = 0
                   OR position('m=''16''' IN normalized_index) = 0
                   OR position('ef_construction=''64''' IN normalized_index) = 0
                THEN
                    RAISE EXCEPTION
                        'ix_chunks_embedding_hnsw has an unexpected definition: %',
                        index_definition;
                END IF;
            END IF;
        END
        $loanlens$;
        """
    )


def downgrade() -> None:
    raise RuntimeError(
        "Downgrade is disabled because dropping chunks.embedding would discard stored vectors"
    )
