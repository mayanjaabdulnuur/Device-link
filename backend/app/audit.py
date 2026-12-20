import json
from typing import Optional

from sqlalchemy.orm import Session

from . import models as m


def log(db: Session, actor_type: str, actor_id: Optional[int], actor_label: Optional[str], action: str,
        target_type: Optional[str] = None, target_id: Optional[str] = None, detail=None,
        ip: Optional[str] = None, category: str = "activity") -> None:
    """Adds an audit row to the session; the caller commits."""
    db.add(m.AuditLog(
        category=category, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label,
        action=action, target_type=target_type, target_id=str(target_id) if target_id is not None else None,
        detail=json.dumps(detail) if detail is not None and not isinstance(detail, str) else detail, ip=ip))
