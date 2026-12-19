"""Rename Task to Initiative and progress to effort_ratio.

The entity attached to a Key Result is an Initiative: deliberate change work
that serves an outcome. Its time-based measure is ``effort_ratio`` (time spent
versus estimate, which may exceed 100 and never feeds outcome scores).

The migration is idempotent because the SQLite bootstrap path builds the schema
from the current SQLModel metadata before Alembic adopts the install. On
PostgreSQL the baseline revision creates the legacy ``task`` / ``progress`` /
``task_id`` objects, so this revision renames them in place.

Revision ID: initiative_naming_effort_ratio
Revises: user_external_identity
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "initiative_naming_effort_ratio"
down_revision: Union[str, Sequence[str], None] = "user_external_identity"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_INITIATIVE_INDEX_RENAMES = {
    "ix_task_deadline_progress": "ix_initiative_deadline_effort",
    "ix_task_external_id": "ix_initiative_external_id",
    "ix_task_key_result_id": "ix_initiative_key_result_id",
    "ix_task_owner_id": "ix_initiative_owner_id",
    "ix_task_status_kr": "ix_initiative_status_kr",
    "ix_task_team_id": "ix_initiative_team_id",
    "ix_task_timer_started_at": "ix_initiative_timer_started_at",
    "ix_task_title": "ix_initiative_title",
}
_WORK_LOG_INDEX_RENAMES = {
    "ix_work_log_task_id": "ix_work_log_initiative_id",
    "ix_work_log_task_start": "ix_work_log_initiative_start",
    "ux_work_log_task_open": "ux_work_log_initiative_open",
}
_INITIATIVE_CONSTRAINT_RENAMES = {
    "ck_task_progress_non_negative": "ck_initiative_effort_ratio_non_negative",
    "ck_task_estimated_minutes_non_negative": "ck_initiative_estimated_minutes_non_negative",
    "ck_task_total_time_spent_non_negative": "ck_initiative_total_time_spent_non_negative",
}

_INITIATIVE_INDEXES = [
    ("ix_initiative_deadline_effort", ["deadline", "effort_ratio"], False),
    ("ix_initiative_external_id", ["external_id"], False),
    ("ix_initiative_key_result_id", ["key_result_id"], False),
    ("ix_initiative_owner_id", ["owner_id"], False),
    ("ix_initiative_status_kr", ["status", "key_result_id"], False),
    ("ix_initiative_team_id", ["team_id"], False),
    ("ix_initiative_timer_started_at", ["timer_started_at"], False),
    ("ix_initiative_title", ["title"], False),
]


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _columns(table: str) -> set[str]:
    if table not in _tables():
        return set()
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _index_names(table: str) -> set[str]:
    if table not in _tables():
        return set()
    return {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table)}


def _pg_type_exists(name: str) -> bool:
    if not _is_postgres():
        return False
    bind = op.get_bind()
    row = bind.execute(
        sa.text(
            "SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace "
            "WHERE t.typname = :name AND n.nspname = current_schema()"
        ),
        {"name": name},
    ).first()
    return row is not None


def _rename_postgres_indexes(table: str, mapping: dict[str, str]) -> None:
    if not _is_postgres():
        return
    existing = _index_names(table)
    for old_name, new_name in mapping.items():
        if old_name in existing and new_name not in existing:
            op.execute(f'ALTER INDEX "{old_name}" RENAME TO "{new_name}"')
        elif old_name in existing and new_name in existing:
            op.drop_index(old_name, table_name=table)


def _rename_postgres_constraints(table: str, mapping: dict[str, str]) -> None:
    if not _is_postgres():
        return
    bind = op.get_bind()
    for old_name, new_name in mapping.items():
        row = bind.execute(
            sa.text(
                "SELECT 1 FROM pg_constraint WHERE conname = :name "
                "AND conrelid = to_regclass(:table)"
            ),
            {"name": old_name, "table": table},
        ).first()
        new_row = bind.execute(
            sa.text(
                "SELECT 1 FROM pg_constraint WHERE conname = :name "
                "AND conrelid = to_regclass(:table)"
            ),
            {"name": new_name, "table": table},
        ).first()
        if row and not new_row:
            op.execute(
                f'ALTER TABLE "{table}" RENAME CONSTRAINT "{old_name}" TO "{new_name}"'
            )


def _postgres_rename_fk(table: str, old_name: str, new_name: str) -> None:
    if not _is_postgres():
        return
    bind = op.get_bind()
    row = bind.execute(
        sa.text(
            "SELECT 1 FROM pg_constraint WHERE conname = :name "
            "AND conrelid = to_regclass(:table)"
        ),
        {"name": old_name, "table": table},
    ).first()
    if row:
        op.execute(
            f'ALTER TABLE "{table}" RENAME CONSTRAINT "{old_name}" TO "{new_name}"'
        )


def _rename_column(table: str, old_name: str, new_name: str) -> None:
    columns = _columns(table)
    if old_name in columns and new_name not in columns:
        op.execute(f'ALTER TABLE "{table}" RENAME COLUMN "{old_name}" TO "{new_name}"')


def _rename_table(old_name: str, new_name: str) -> None:
    tables = _tables()
    if old_name in tables and new_name not in tables:
        op.rename_table(old_name, new_name)


def _drop_sqlite_index(table: str, name: str) -> None:
    if name in _index_names(table):
        op.drop_index(name, table_name=table)


def _ensure_sqlite_indexes(table: str, definitions: list[tuple[str, list[str], bool]]) -> None:
    """SQLite has no ALTER INDEX RENAME; recreate canonical index names."""
    existing_columns = _columns(table)
    existing_indexes = _index_names(table)
    for name, cols, unique in definitions:
        if not set(cols) <= existing_columns:
            continue
        if name in existing_indexes:
            continue
        op.create_index(name, table, cols, unique=unique)


def _ensure_partial_unique_open_log() -> None:
    table = "work_log"
    name = "ux_work_log_initiative_open"
    if "initiative_id" not in _columns(table) or name in _index_names(table):
        return
    predicate = sa.text("end_time IS NULL")
    op.create_index(
        name,
        table,
        ["initiative_id"],
        unique=True,
        postgresql_where=predicate,
        sqlite_where=predicate,
    )


def upgrade() -> None:
    _rename_table("task", "initiative")

    if "initiative" in _tables():
        if _is_postgres():
            if _pg_type_exists("taskstatus"):
                op.execute("ALTER TYPE taskstatus RENAME TO initiativestatus")
            _rename_postgres_constraints("initiative", _INITIATIVE_CONSTRAINT_RENAMES)
            _rename_postgres_indexes("initiative", _INITIATIVE_INDEX_RENAMES)
        else:
            # Drop old SQLite index names before creating canonical ones.
            for old_name in _INITIATIVE_INDEX_RENAMES:
                _drop_sqlite_index("initiative", old_name)

        _rename_column("initiative", "progress", "effort_ratio")

        if not _is_postgres():
            _ensure_sqlite_indexes("initiative", _INITIATIVE_INDEXES)
        else:
            # If a partial install was created without all expected indexes,
            # add the missing canonical ones.
            existing = _index_names("initiative")
            for name, cols, unique in _INITIATIVE_INDEXES:
                if name not in existing:
                    op.create_index(name, "initiative", cols, unique=unique)

    if "work_log" in _tables():
        if _is_postgres():
            _rename_postgres_indexes("work_log", _WORK_LOG_INDEX_RENAMES)
        else:
            for old_name in _WORK_LOG_INDEX_RENAMES:
                _drop_sqlite_index("work_log", old_name)

        _rename_column("work_log", "task_id", "initiative_id")

        if _is_postgres():
            _postgres_rename_fk(
                "work_log", "work_log_task_id_fkey", "work_log_initiative_id_fkey"
            )

        if not _is_postgres():
            _ensure_sqlite_indexes(
                "work_log",
                [
                    ("ix_work_log_initiative_id", ["initiative_id"], False),
                    (
                        "ix_work_log_initiative_start",
                        ["initiative_id", "start_time"],
                        False,
                    ),
                    ("ix_work_log_start_time", ["start_time"], False),
                ],
            )
        _ensure_partial_unique_open_log()


def downgrade() -> None:
    # Reverse the rename, preserving the old names expected at
    # ``user_external_identity``.
    if "work_log" in _tables():
        if not _is_postgres():
            for name in _WORK_LOG_INDEX_RENAMES.values():
                _drop_sqlite_index("work_log", name)
        _rename_column("work_log", "initiative_id", "task_id")
        if _is_postgres():
            _postgres_rename_fk(
                "work_log", "work_log_initiative_id_fkey", "work_log_task_id_fkey"
            )
            _rename_postgres_indexes(
                "work_log",
                {new: old for old, new in _WORK_LOG_INDEX_RENAMES.items()},
            )
        else:
            _ensure_sqlite_indexes(
                "work_log",
                [
                    ("ix_work_log_task_id", ["task_id"], False),
                    ("ix_work_log_task_start", ["task_id", "start_time"], False),
                    ("ix_work_log_start_time", ["start_time"], False),
                ],
            )
            name = "ux_work_log_task_open"
            if "task_id" in _columns("work_log") and name not in _index_names(
                "work_log"
            ):
                predicate = sa.text("end_time IS NULL")
                op.create_index(
                    name,
                    "work_log",
                    ["task_id"],
                    unique=True,
                    postgresql_where=predicate,
                    sqlite_where=predicate,
                )

    if "initiative" in _tables():
        if not _is_postgres():
            for name in _INITIATIVE_INDEX_RENAMES.values():
                _drop_sqlite_index("initiative", name)
        _rename_column("initiative", "effort_ratio", "progress")
        if _is_postgres():
            _rename_postgres_constraints(
                "initiative",
                {new: old for old, new in _INITIATIVE_CONSTRAINT_RENAMES.items()},
            )
            _rename_postgres_indexes(
                "initiative",
                {new: old for old, new in _INITIATIVE_INDEX_RENAMES.items()},
            )
            if _pg_type_exists("initiativestatus"):
                op.execute("ALTER TYPE initiativestatus RENAME TO taskstatus")
        else:
            _ensure_sqlite_indexes(
                "initiative",
                [
                    ("ix_task_deadline_progress", ["deadline", "progress"], False),
                    ("ix_task_external_id", ["external_id"], False),
                    ("ix_task_key_result_id", ["key_result_id"], False),
                    ("ix_task_owner_id", ["owner_id"], False),
                    ("ix_task_status_kr", ["status", "key_result_id"], False),
                    ("ix_task_team_id", ["team_id"], False),
                    ("ix_task_timer_started_at", ["timer_started_at"], False),
                    ("ix_task_title", ["title"], False),
                ],
            )

    _rename_table("initiative", "task")
