"""Replace the knowledge base IVFFlat index with HNSW

The IVFFlat index on knowledge_base_chunks.embedding was created by a migration
against an empty table. IVFFlat is a trained index: its k-means centroids come from
the rows present at build time, so centroids built on no rows describe nothing.
Once the planner starts using the index, recall collapses — measured at 42% on 10k
vectors, and 50.7% on the 336 chunks in production — silently, with no error and
plausible-looking results.

HNSW has no training step. Its graph is built incrementally as rows are inserted,
so creating it on an empty table is correct and no rebuild is ever needed after an
import.

The drop is tolerant: this migration meets databases in unknown states, including
any that received the manual REINDEX workaround.

CONCURRENTLY is deliberately not used — Alembic runs migrations in a transaction,
which forbids it. On a deployment where the write lock would matter, build the
index by hand outside the migration and stamp this revision.

WARNING: downgrade() restores the defective index. Retrieval quality drops back to
roughly half, and nothing reports it.

Revision ID: b3d7c1a95e42
Revises: c7a1e4f93b26
Create Date: 2026-08-10

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b3d7c1a95e42"
down_revision: Union[str, None] = "c7a1e4f93b26"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_kb_chunks_embedding_ivfflat")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_kb_chunks_embedding_hnsw "
        "ON knowledge_base_chunks USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    # Restores the index whose recall this migration exists to fix.
    op.execute("DROP INDEX IF EXISTS ix_kb_chunks_embedding_hnsw")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_kb_chunks_embedding_ivfflat "
        "ON knowledge_base_chunks USING ivfflat (embedding vector_cosine_ops) "
        "WITH (lists = 100)"
    )
