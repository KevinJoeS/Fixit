"""The migrations must build exactly the schema the models describe, and undo it."""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

import app.models  # noqa: F401 - registers every table
from app.database.base import Base
from tests.conftest import TEST_URL, alembic_config


def test_migrations_match_the_models_and_can_be_undone(engine):
    url = TEST_URL.set(database=f"{TEST_URL.database}_migrations")
    admin = create_engine(TEST_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{url.database}"'))
        connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    config = alembic_config()
    config.attributes["url"] = url.render_as_string(hide_password=False)
    own = create_engine(url)
    try:
        command.upgrade(config, "head")
        with own.connect() as connection:
            context = MigrationContext.configure(connection, opts={"compare_type": True})
            assert compare_metadata(context, Base.metadata) == []
        assert len(inspect(own).get_table_names()) == len(Base.metadata.tables) + 1  # and alembic_version
        command.downgrade(config, "base")
        assert inspect(own).get_table_names() == ["alembic_version"]
        assert inspect(own).get_enums() == []

        # Removing the sign-in keeps every profile, and can be undone.
        command.upgrade(config, "ca4921a20c68")
        with own.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, name, email, password_hash, currency, token_version) "
                    "VALUES (gen_random_uuid(), 'Asha', 'a@example.com', 'x', 'INR', 0)"
                )
            )
        command.upgrade(config, "head")
        with own.connect() as connection:
            assert connection.execute(text("SELECT name, currency FROM users")).all() == [("Asha", "INR")]
        assert {"email", "password_hash"}.isdisjoint(c["name"] for c in inspect(own).get_columns("users"))
        command.downgrade(config, "ca4921a20c68")
        with own.connect() as connection:
            assert connection.scalar(text("SELECT name FROM users WHERE email LIKE '%@invalid'")) == "Asha"
    finally:
        own.dispose()
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{url.database}"'))
        admin.dispose()
