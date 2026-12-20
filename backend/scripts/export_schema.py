"""Generate reviewable PostgreSQL DDL, RLS, ERD and relationship schema from actual metadata."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_mock_engine
from sqlalchemy.dialects.postgresql import dialect
from app.database import Base
from app.migrations import install_guards
from app.rls import install_rls

root = Path(__file__).resolve().parents[2]
target = root / "backend" / "migrations"
target.mkdir(exist_ok=True)
statements = []
pg = dialect()


def collect(sql, *args, **kwargs):
    statements.append("\n".join(line.rstrip() for line in str(sql.compile(dialect=pg)).strip().splitlines()) + ";")


mock = create_mock_engine("postgresql+psycopg://", collect)
Base.metadata.create_all(mock)
(target / "001_schema.sql").write_text("\n\n".join(statements) + "\n", encoding="utf-8")


class Collector:
    dialect = pg

    def __init__(self):
        self.statements = []

    def exec_driver_sql(self, value):
        self.statements.append(value.rstrip(";") + ";")


collector = Collector()
install_guards(collector)
install_rls(collector)
(target / "002_security.sql").write_text(
    "\n\n".join(collector.statements) + "\n", encoding="utf-8"
)
relationships = []
mermaid = ["# ERD từ schema thực tế", "", "```mermaid", "erDiagram"]
for table in Base.metadata.sorted_tables:
    mermaid.append(f"  {table.name} {{")
    for c in table.columns:
        kind = (
            "json"
            if "JSON" in str(c.type)
            else "number"
            if str(c.type).startswith(("NUMERIC", "INTEGER"))
            else "string"
        )
        key = " PK" if c.primary_key else " FK" if c.foreign_keys else ""
        mermaid.append(f"    {kind} {c.name}{key}")
    mermaid.append("  }")
    for fk in table.foreign_keys:
        relationships.append(
            f"| {table.name}.{fk.parent.name} | {fk.target_fullname} | {'YES' if fk.parent.nullable else 'NO'} | {fk.ondelete or 'RESTRICT'} |"
        )
        left = "|o" if fk.parent.nullable else "||"
        unique = fk.parent.unique or any(
            index.unique and list(index.columns) == [fk.parent]
            for index in table.indexes
        )
        right = "o|" if unique else "o{"
        mermaid.append(
            f'  {fk.column.table.name} {left}--{right} {table.name} : "{fk.parent.name}"'
        )
mermaid.append("```")
(root / "docs" / "ERD.md").write_text("\n".join(mermaid) + "\n", encoding="utf-8")
(root / "docs" / "RELATIONSHIPS.md").write_text(
    "# Relationship schema\n\nSinh từ SQLAlchemy metadata; không suy đoán quan hệ từ giao diện.\n\n| Khóa ngoại | Tham chiếu | Nullable | On delete |\n| --- | --- | --- | --- |\n"
    + "\n".join(relationships)
    + "\n",
    encoding="utf-8",
)
print(
    f"Exported {len(Base.metadata.tables)} tables and {len(relationships)} foreign keys."
)
