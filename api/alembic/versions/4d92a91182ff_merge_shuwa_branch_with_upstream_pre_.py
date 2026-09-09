"""Merge our branch with upstream's pre_call_fetch_mode migration

The second time rebasing has produced two alembic heads, and for the same
structural reason as Round 0006: our work and upstream's both descend from
d4b83a1f6c27. Here that is our own merge revision 8295ed5886f9 and upstream's
f3a1c47b9e02. Two heads make `alembic upgrade head` fail outright — which is
what scripts/start_services_docker.sh runs, under `set -e` — so the API
container would not start at all.

A merge, not a re-parent: the deployment's alembic_version is already stamped
8295ed5886f9, so re-parenting f3a1c47b9e02 onto it would leave alembic believing
the database was at head, and upstream's data migration would silently never
run. A merge revision has both as parents, so a database stamped at either one
walks to the other and then here.

Nothing to do in the upgrade — a merge revision joins the graph, it does not
change the schema.

Expect this every time upstream adds a migration while we carry one of our own.
The fix is always this, and never a re-parent.

Revision ID: 4d92a91182ff
Revises: 8295ed5886f9, f3a1c47b9e02
Create Date: 2026-08-22

"""

from typing import Sequence, Union

# revision identifiers, used by Alembic.
revision: str = "4d92a91182ff"
down_revision: Union[str, Sequence[str], None] = ("8295ed5886f9", "f3a1c47b9e02")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
