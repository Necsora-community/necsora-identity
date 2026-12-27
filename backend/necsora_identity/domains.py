"""Fields with a finite set of values.

Each set is a domain table, ``enum_<domain>``, referenced by primary key. The application keeps
reading, filtering and writing the ``code``: :func:`domain_field` translates it. A code outside
its validity dates stays readable but cannot be written.
"""

from datetime import UTC, datetime

from necsora_core.tables import authorship_columns, primary_key
from sqlalchemy import Column, Date, String, event, inspect, or_, select
from sqlalchemy.orm import column_property


def domain_table(base: type, domain: str) -> type:
    table = f"enum_{domain}"
    created_by, updated_by = authorship_columns()
    columns = {
        f"id_{table}": primary_key(table),
        "code": Column(String(40), nullable=False, unique=True),
        "description": Column(String(200), nullable=False),
        "description_it": Column(String(200), nullable=False),
        "description_en": Column(String(200), nullable=False),
        "valid_from": Column(Date, nullable=False),
        "valid_to": Column(Date),  # included; empty: still valid
        "created_by": created_by,
        "updated_by": updated_by,
    }
    name = "Enum" + domain.title().replace("_", "")
    return type(name, (base,), {"__tablename__": table, **columns})


def domain_field(model: type, name: str, domain: type, *, default: str | None = None) -> None:
    """Add to ``model`` the attribute ``name``: the code of the row its ``id_enum_…`` column
    references."""
    foreign_key = f"id_{domain.__tablename__}"
    key = getattr(domain, foreign_key)
    code = select(domain.code).where(key == getattr(model, foreign_key)).correlate_except(domain)
    setattr(model, name, column_property(code.scalar_subquery()))

    def write_key(mapper, connection, target) -> None:
        if not inspect(target).attrs[name].history.added:
            return
        value = getattr(target, name)
        today = datetime.now(UTC).date()
        valid = select(key).where(
            domain.code == value,
            domain.valid_from <= today,
            or_(domain.valid_to.is_(None), domain.valid_to >= today),
        )
        found = None if value is None else connection.scalar(valid)
        if value is not None and found is None:
            raise ValueError(f"{value!r} is not a valid value of {domain.__tablename__}")
        setattr(target, foreign_key, found)

    event.listen(model, "before_insert", write_key)
    event.listen(model, "before_update", write_key)
    if default is not None:
        event.listen(model, "init", lambda target, args, kwargs: kwargs.setdefault(name, default))
