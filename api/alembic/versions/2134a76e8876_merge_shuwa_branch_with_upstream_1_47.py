"""Merge our branch with upstream 1.47

The third time rebasing has produced two alembic heads, for the same structural
reason as Rounds 0006 and 0009: our work and upstream's both descend from one
revision. Here the branch point is f3a1c47b9e02, from which our merge revision
4d92a91182ff and upstream's chain c4e21b7f80a9 -> 6d7b40a9c2e1 -> 3a7b91c5d402
both descend. Two heads make `alembic upgrade head` fail outright -- which is
what scripts/start_services_docker.sh runs, under `set -e` -- so the API
container would not start at all.

A merge, not a re-parent: the deployment's alembic_version is stamped at
4d92a91182ff, so re-parenting upstream's chain onto it would leave alembic
believing the database was at head, and c4e21b7f80a9's data migration would
silently never run. A merge revision has both as parents, so a database stamped
at either one walks to the other and then here.

4d92a91182ff's own ancestry still runs through the knowledge-base revision
b3d7c1a95e42 although Round 0014 removed that feature's code: a migration is
history, not a live feature, and the live stamp's ancestry references it.

Nothing to do in the upgrade -- a merge revision joins the graph, it does not
change the schema.

Revision ID: 2134a76e8876
Revises: 4d92a91182ff, 3a7b91c5d402
Create Date: 2026-09-19

"""

from typing import Sequence, Union

# revision identifiers, used by Alembic.
revision: str = "2134a76e8876"
down_revision: Union[str, Sequence[str], None] = ("4d92a91182ff", "3a7b91c5d402")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
