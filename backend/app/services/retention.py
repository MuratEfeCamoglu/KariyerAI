from datetime import datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models import Application, AuditLog, Candidate, CVCheck, Job, User
from app.services import audit
from app.storage.files import FileStorage

GUEST_RETENTION = timedelta(days=30)


def purge_inactive_guests(db: Session, storage: FileStorage, *, now: datetime) -> int:
    """30 gün kullanılmayan misafir çalışma alanlarını tüm verisi ve dosyalarıyla siler.

    Misafirin yüklediği CV'ler başkalarına aittir (KVKK); hesapsız veri süresiz tutulmaz.
    Hesaplı kullanıcılara dokunulmaz. Silinen misafir sayısını döner.
    """
    cutoff = now - GUEST_RETENTION
    guests = [
        user
        for user in db.scalars(select(User).where(User.email.is_(None)))
        if (user.last_seen_at or user.created_at) < cutoff
    ]
    stored_paths: list[str] = []
    for guest in guests:
        stored_paths.extend(_delete_workspace(db, guest.id))
        audit.record(db, actor_id=None, action="user.purge", entity_type="user", entity_id=guest.id)
    db.commit()
    # Dosyalar kayıtlar silindikten sonra silinir: DB işlemi başarısız olursa dosya kaybolmasın.
    for stored_path in stored_paths:
        storage.delete(stored_path)
    return len(guests)


def _delete_workspace(db: Session, user_id: int) -> list[str]:
    job_ids = select(Job.id).where(Job.created_by == user_id).scalar_subquery()
    candidate_ids = list(
        db.scalars(select(Application.candidate_id).where(Application.job_id.in_(job_ids)))
    )
    stored_paths = list(
        db.scalars(select(Candidate.stored_path).where(Candidate.id.in_(candidate_ids)))
    )
    stored_paths += db.scalars(select(CVCheck.stored_path).where(CVCheck.owner_id == user_id))

    # Başvurular ve notlar adaylarla birlikte ON DELETE CASCADE ile silinir.
    db.execute(delete(Candidate).where(Candidate.id.in_(candidate_ids)))
    db.execute(delete(Job).where(Job.created_by == user_id))
    db.execute(delete(CVCheck).where(CVCheck.owner_id == user_id))
    # Denetim kayıtları kalır (yalnızca id/durum içerir); silinen kullanıcıya bağ kopar.
    db.execute(update(AuditLog).where(AuditLog.actor_id == user_id).values(actor_id=None))
    db.execute(delete(User).where(User.id == user_id))
    return stored_paths
