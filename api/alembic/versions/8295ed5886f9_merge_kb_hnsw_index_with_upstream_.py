"""Merge our HNSW index branch with upstream's telephony trunks branch

Rebasing onto upstream 689ca048 put two migrations on the same parent
(c7a1e4f93b26): our b3d7c1a95e42 (HNSW index) and upstream's d4b83a1f6c27
(telephony trunks). Two heads make `alembic upgrade head` — which is what
scripts/start_services_docker.sh runs, under `set -e` — fail outright, so the
API container would not start at all.

This is a merge and not a re-parent. Re-parenting b3d7c1a95e42 onto
d4b83a1f6c27 reads as the tidier fix, but our deployment's alembic_version is
already stamped b3d7c1a95e42: alembic would see the database at the new head,
conclude there was nothing to do, and never create the telephony trunks table.
The failure would arrive later, as a missing relation at runtime.

A merge revision has both as parents, so a database stamped at either one walks
to the other and then here. Nothing is applied twice, and both orders work.

There is nothing to do in the upgrade — a merge revision exists to join the
graph, not to change the schema.

Revision ID: 8295ed5886f9
Revises: b3d7c1a95e42, d4b83a1f6c27
Create Date: 2026-08-20

"""

from typing import Sequence, Union

# revision identifiers, used by Alembic.
revision: str = "8295ed5886f9"
down_revision: Union[str, Sequence[str], None] = ("b3d7c1a95e42", "d4b83a1f6c27")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
