"""Adds policy_versions and policy_acceptances. create_all only creates tables that do not exist yet,
so this is safe on fresh databases (0001 already made them) and on databases created before policies existed."""


def upgrade(engine):
    from backend.app import models  # noqa: F401
    from backend.app.database import Base
    Base.metadata.create_all(engine)
