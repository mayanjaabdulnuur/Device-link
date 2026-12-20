"""Initial schema: users, administrators, devices, monitoring data, credentials, audit logs."""


def upgrade(engine):
    from backend.app import models  # noqa: F401  (registers tables)
    from backend.app.database import Base
    Base.metadata.create_all(engine)
