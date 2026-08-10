"""轻量列迁移：create_all 只建新表，已有表新增列需 ALTER TABLE。

用法：main.py lifespan 中调用 ensure_columns(engine)。
"""

import sqlalchemy as sa
from sqlalchemy import text


def ensure_columns(engine):
    """为已有表补充新增列（幂等：列已存在则跳过）。"""
    migrations = [
        ("stock_pool", "strategy_id", "INTEGER"),
        ("holding", "strategy_id", "INTEGER"),
    ]
    inspector = sa.inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table, column, col_type in migrations:
            if table not in existing_tables:
                continue
            existing_cols = {c["name"] for c in inspector.get_columns(table)}
            if column not in existing_cols:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"))
