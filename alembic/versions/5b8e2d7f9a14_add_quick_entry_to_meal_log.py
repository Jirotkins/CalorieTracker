"""Add quick entry (custom food) columns to meal_log

Revision ID: 5b8e2d7f9a14
Revises: 8d2f4a6c1e93
Create Date: 2026-11-28 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5b8e2d7f9a14'
down_revision: Union[str, Sequence[str], None] = '8d2f4a6c1e93'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Hodnoty na 100 g u rychlého zápisu (kalorie celé číslo, ostatní desetinné)
NUTRIENT_COLUMNS = (
    ('custom_calories_per_100g', sa.Integer()),
    ('custom_fat_per_100g', sa.Float()),
    ('custom_saturates_per_100g', sa.Float()),
    ('custom_carbs_per_100g', sa.Float()),
    ('custom_sugar_per_100g', sa.Float()),
    ('custom_protein_per_100g', sa.Float()),
    ('custom_salt_per_100g', sa.Float()),
)


def upgrade() -> None:
    """Upgrade schema."""
    # Rychlý zápis: záznam bez jídla/receptu, název a makra jsou přímo v záznamu
    with op.batch_alter_table('meal_log', schema=None) as batch_op:
        batch_op.add_column(sa.Column('custom_name', sa.String(), nullable=True))
        for name, column_type in NUTRIENT_COLUMNS:
            batch_op.add_column(sa.Column(name, column_type, nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('meal_log', schema=None) as batch_op:
        for name, _ in reversed(NUTRIENT_COLUMNS):
            batch_op.drop_column(name)
        batch_op.drop_column('custom_name')
