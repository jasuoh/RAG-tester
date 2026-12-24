"""Runs migrations on the connection that Repo.open passes in."""

from alembic import context

from rag_tester.store.tables import Base

context.configure(
    connection=context.config.attributes["connection"],
    target_metadata=Base.metadata,
    render_as_batch=True,
)
with context.begin_transaction():
    context.run_migrations()
