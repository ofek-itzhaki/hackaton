"""Documents split into sections, so search returns the passage and its heading.

The sections of documents that already exist are created when the server starts.
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade():
    op.create_table(
        "sections",
        sa.Column("id", sa.String(48), primary_key=True),
        sa.Column("document_id", sa.String(40), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("heading", sa.String(255)),
        sa.Column("content", sa.Text(), nullable=False),
    )
    op.create_index("ix_sections_document_id", "sections", ["document_id"])


def downgrade():
    op.drop_index("ix_sections_document_id", "sections")
    op.drop_table("sections")
