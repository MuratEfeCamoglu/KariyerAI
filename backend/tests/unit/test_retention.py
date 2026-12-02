from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Application,
    AuditLog,
    Candidate,
    CVCheck,
    EducationLevel,
    Job,
    JobStatus,
    Note,
    ProcessingStatus,
    User,
    UserRole,
)
from app.services import audit
from app.services.retention import purge_inactive_guests
from app.storage.files import FileStorage

NOW = datetime(2026, 10, 21, 12, 0, tzinfo=UTC)


def _guest(db: Session, *, last_seen_days_ago: int) -> User:
    user = User(
        email=None,
        full_name="",
        password_hash=None,
        role=UserRole.MEMBER,
        created_at=NOW - timedelta(days=60),
        last_seen_at=NOW - timedelta(days=last_seen_days_ago),
    )
    db.add(user)
    db.flush()
    return user


def _workspace(db: Session, storage: FileStorage, owner: User) -> list[str]:
    """İlan + aday + başvuru + not + değerlendirme + denetim kaydı; dosya adlarını döner."""
    job = Job(
        title="İlan",
        required_skills=["Python"],
        min_education=EducationLevel.NONE,
        status=JobStatus.OPEN,
        created_by=owner.id,
    )
    cv_file = storage.save(b"%PDF aday", "pdf")
    candidate = Candidate(
        original_filename="aday.pdf",
        stored_path=cv_file,
        file_hash="c" * 64,
        cv_text="Python",
        parse_status=ProcessingStatus.DONE,
    )
    db.add_all([job, candidate])
    db.flush()
    application = Application(job_id=job.id, candidate_id=candidate.id)
    db.add(application)
    db.flush()
    db.add(Note(application_id=application.id, author_id=owner.id, body="not"))
    check_file = storage.save(b"%PDF kendi", "pdf")
    db.add(
        CVCheck(
            owner_id=owner.id,
            title="Hedef",
            required_skills=["Python"],
            min_education=EducationLevel.NONE,
            original_filename="cv.pdf",
            stored_path=check_file,
            file_hash="d" * 64,
        )
    )
    audit.record(db, actor_id=owner.id, action="job.create", entity_type="job", entity_id=job.id)
    db.commit()
    return [cv_file, check_file]


def test_purges_inactive_guest_with_all_data_and_files(db: Session, storage: FileStorage) -> None:
    old = _guest(db, last_seen_days_ago=31)
    old_id = old.id
    files = _workspace(db, storage, old)

    assert purge_inactive_guests(db, storage, now=NOW) == 1

    db.expire_all()
    assert db.get(User, old_id) is None
    for model in (Job, Candidate, Application, Note, CVCheck):
        assert db.scalars(select(model)).all() == []
    for name in files:
        assert not storage.path_for(name).exists()
    job_log = db.scalars(select(AuditLog).where(AuditLog.action == "job.create")).one()
    assert job_log.actor_id is None
    purge_log = db.scalars(select(AuditLog).where(AuditLog.action == "user.purge")).one()
    assert purge_log.entity_id == old_id
    assert purge_log.actor_id is None
    assert purge_log.payload == {}


def test_keeps_recent_guests_and_accounts(
    db: Session, storage: FileStorage, recruiter: User
) -> None:
    recent = _guest(db, last_seen_days_ago=29)
    files = _workspace(db, storage, recent)
    recruiter.last_seen_at = NOW - timedelta(days=90)
    db.commit()

    assert purge_inactive_guests(db, storage, now=NOW) == 0

    assert db.get(User, recent.id) is not None
    assert db.get(User, recruiter.id) is not None
    assert all(storage.path_for(name).exists() for name in files)


def test_never_seen_guest_uses_created_at(db: Session, storage: FileStorage) -> None:
    db.add(
        User(
            email=None,
            full_name="",
            password_hash=None,
            role=UserRole.MEMBER,
            created_at=NOW - timedelta(days=31),
        )
    )
    db.commit()

    assert purge_inactive_guests(db, storage, now=NOW) == 1
