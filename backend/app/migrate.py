"""Tiny versioned migration runner. Migration files live in /migrations and expose upgrade(engine)."""
import importlib.util
import sys
from pathlib import Path

from sqlalchemy import text

from .config import BASE_DIR, MIGRATIONS_DIR
from .database import engine


def run_migrations() -> list:
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS schema_migrations ("
                          "version VARCHAR(100) PRIMARY KEY, applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP)"))
        applied = {r[0] for r in conn.execute(text("SELECT version FROM schema_migrations"))}
    done = []
    files = sorted(Path(MIGRATIONS_DIR).glob("[0-9][0-9][0-9][0-9]_*.py"))
    if not files:
        raise RuntimeError(f"No migration files found in {MIGRATIONS_DIR}. The 'migrations' folder must be in the repository "
                           "root next to 'backend' and contain 0001_initial.py - the database tables cannot be created without it.")
    for path in files:
        if path.stem in applied:
            continue
        spec = importlib.util.spec_from_file_location(f"dl_migration_{path.stem}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.upgrade(engine)
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO schema_migrations (version) VALUES (:v)"), {"v": path.stem})
        done.append(path.stem)
    return done


if __name__ == "__main__":
    print("Applied:", run_migrations() or "nothing (already up to date)")
