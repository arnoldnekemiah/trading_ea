"""The Alembic migration builds the same schema as the models."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.models import Base

ROOT = Path(__file__).resolve().parent.parent


def _config(url: str) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    return config


def test_upgrade_matches_the_models_and_downgrade_removes_everything(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'licence.db'}"
    config = _config(url)
    engine = create_engine(url)

    command.upgrade(config, "head")
    tables = set(inspect(engine).get_table_names())
    assert tables == {"licences", "activations", "checks", "alembic_version"}
    for table in Base.metadata.sorted_tables:
        migrated = {column["name"] for column in inspect(engine).get_columns(table.name)}
        assert migrated == {column.name for column in table.columns}, table.name
    checks = [constraint["name"] for constraint in inspect(engine).get_check_constraints("licences")]
    assert checks == ["ck_licences_max_logins_positive"]
    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert differences == []

    command.downgrade(config, "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    engine.dispose()
