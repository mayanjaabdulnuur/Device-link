"""Terms of Service / Privacy Policy versioning and acceptance logic."""
import re
from typing import Dict, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as m
from .config import settings
from .legal_content import PRIVACY_V1, TERMS_V1

DOC_TYPES = ("terms", "privacy")
VERSION_RE = re.compile(r"^[0-9]+(\.[0-9]+){0,2}$")


def iso(dt):
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def render_body(text: str) -> str:
    """Fills operator placeholders at read time, so changing CONTACT_EMAIL needs no new version."""
    contact = settings.contact_email or "[contact email not configured yet]"
    return text.replace("{{CONTACT_EMAIL}}", contact).replace("{{OPERATOR_NAME}}", settings.operator_name)


def policy_dict(p: m.PolicyVersion, full: bool = True) -> dict:
    d = {"id": p.id, "doc_type": p.doc_type, "version": p.version, "title": p.title,
         "change_summary": p.change_summary, "material": p.material, "is_current": p.is_current,
         "published_at": iso(p.published_at)}
    if full:
        d["body"] = render_body(p.body)
    return d


def current_policy(db: Session, doc_type: str) -> Optional[m.PolicyVersion]:
    return db.scalar(select(m.PolicyVersion).where(
        m.PolicyVersion.doc_type == doc_type, m.PolicyVersion.is_current.is_(True))
        .order_by(m.PolicyVersion.id.desc()).limit(1))


def current_policies(db: Session) -> Dict[str, Optional[m.PolicyVersion]]:
    return {t: current_policy(db, t) for t in DOC_TYPES}


def required_ids(db: Session) -> Dict[str, Optional[int]]:
    """Newest *material* version of each document - a user must have accepted at least this one."""
    return {t: db.scalar(select(func.max(m.PolicyVersion.id)).where(
        m.PolicyVersion.doc_type == t, m.PolicyVersion.material.is_(True))) for t in DOC_TYPES}


def has_accepted_current(db: Session, user_id: int) -> bool:
    req = required_ids(db)
    q = select(m.PolicyAcceptance.id).where(m.PolicyAcceptance.user_id == user_id,
                                            m.PolicyAcceptance.status == "accepted")
    if req["terms"] is not None:
        q = q.where(m.PolicyAcceptance.terms_policy_id >= req["terms"])
    if req["privacy"] is not None:
        q = q.where(m.PolicyAcceptance.privacy_policy_id >= req["privacy"])
    return db.scalar(q.limit(1)) is not None


def latest_acceptance(db: Session, user_id: int) -> Optional[m.PolicyAcceptance]:
    return db.scalar(select(m.PolicyAcceptance).where(m.PolicyAcceptance.user_id == user_id)
                     .order_by(m.PolicyAcceptance.id.desc()).limit(1))


def record_acceptance(db: Session, user: m.User, ip: Optional[str], user_agent: Optional[str]) -> m.PolicyAcceptance:
    """Appends an acceptance of the *current* versions (history is never overwritten)."""
    terms, privacy = current_policy(db, "terms"), current_policy(db, "privacy")
    if not terms or not privacy:
        raise RuntimeError("Policies are not published yet")
    rec = m.PolicyAcceptance(user_id=user.id, terms_policy_id=terms.id, privacy_policy_id=privacy.id,
                             terms_version=terms.version, privacy_version=privacy.version, ip=ip,
                             user_agent=(user_agent or "")[:255] or None)
    db.add(rec)
    return rec


def seed_policies(db: Session) -> None:
    """Publishes version 1.0 of each document the first time the app starts."""
    for doc_type, title, body in (("terms", "Terms of Service", TERMS_V1), ("privacy", "Privacy Policy", PRIVACY_V1)):
        exists = db.scalar(select(m.PolicyVersion.id).where(m.PolicyVersion.doc_type == doc_type).limit(1))
        if not exists:
            db.add(m.PolicyVersion(doc_type=doc_type, version="1.0", title=title, body=body.strip(),
                                   change_summary="Initial version.", material=True, is_current=True))
    db.commit()


def publish_policy(db: Session, admin: m.Administrator, doc_type: str, version: str, title: str, body: str,
                   change_summary: Optional[str], material: bool) -> m.PolicyVersion:
    if doc_type not in DOC_TYPES:
        raise ValueError("Unknown document type")
    if not VERSION_RE.match(version):
        raise ValueError("Version must look like 1.1 or 2.0.1")
    if db.scalar(select(m.PolicyVersion.id).where(m.PolicyVersion.doc_type == doc_type,
                                                  m.PolicyVersion.version == version)):
        raise ValueError(f"Version {version} of this document already exists. Published versions cannot be edited - publish a new version number.")
    for old in db.scalars(select(m.PolicyVersion).where(m.PolicyVersion.doc_type == doc_type,
                                                        m.PolicyVersion.is_current.is_(True))):
        old.is_current = False
    row = m.PolicyVersion(doc_type=doc_type, version=version, title=title.strip(), body=body.strip(),
                          change_summary=(change_summary or "").strip() or None, material=material,
                          is_current=True, published_by=admin.id)
    db.add(row)
    return row


def acceptance_stats(db: Session) -> dict:
    total = db.scalar(select(func.count(m.User.id))) or 0
    req = required_ids(db)
    q = select(func.count(func.distinct(m.PolicyAcceptance.user_id))).where(m.PolicyAcceptance.status == "accepted")
    if req["terms"] is not None:
        q = q.where(m.PolicyAcceptance.terms_policy_id >= req["terms"])
    if req["privacy"] is not None:
        q = q.where(m.PolicyAcceptance.privacy_policy_id >= req["privacy"])
    ok = db.scalar(q) or 0
    return {"users_total": total, "users_current": ok, "users_pending": max(total - ok, 0)}
