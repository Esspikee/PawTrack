"""Indexes for the searches the game repeats most.

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

INDEXES = (
    ("animales", ["ultima_latitud"]),
    ("animales", ["fecha_ultimo_avistamiento"]),
    ("animales", ["id_descubridor"]),
    ("avistamientos", ["id_animal"]),
    ("avistamientos", ["id_usuario"]),
    ("confirmaciones", ["id_avistamiento"]),
    ("fotos", ["id_usuario"]),
)


def upgrade() -> None:
    for table, columns in INDEXES:
        op.create_index(f"ix_{table}_{columns[0]}", table, columns)


def downgrade() -> None:
    for table, columns in INDEXES:
        op.drop_index(f"ix_{table}_{columns[0]}", table_name=table)
