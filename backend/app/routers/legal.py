"""Public read-only access to the published Terms of Service and Privacy Policy."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..config import settings
from ..database import get_db
from ..policies import DOC_TYPES, current_policies, current_policy, policy_dict

router = APIRouter(prefix="/api/policies", tags=["policies"])


@router.get("/current")
def current(db: Session = Depends(get_db)):
    cur = current_policies(db)
    return {**{t: policy_dict(p, full=False) for t, p in cur.items() if p},
            "contact_configured": bool(settings.contact_email)}


@router.get("/{doc_type}")
def document(doc_type: str, version: str = "", db: Session = Depends(get_db)):
    if doc_type not in DOC_TYPES:
        raise HTTPException(404, "Document not found.")
    if version:
        p = db.scalar(select(m.PolicyVersion).where(m.PolicyVersion.doc_type == doc_type,
                                                    m.PolicyVersion.version == version))
    else:
        p = current_policy(db, doc_type)
    if not p:
        raise HTTPException(404, "Document not found.")
    history = db.scalars(select(m.PolicyVersion).where(m.PolicyVersion.doc_type == doc_type)
                         .order_by(m.PolicyVersion.id.desc())).all()
    return {**policy_dict(p), "versions": [{"version": h.version, "published_at": policy_dict(h, False)["published_at"],
                                              "is_current": h.is_current} for h in history]}
