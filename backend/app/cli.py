import argparse
import getpass
import os
import sys

from pydantic import TypeAdapter
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select

from app.core.db import SessionLocal
from app.core.errors import ConflictError
from app.models.job import Job
from app.models.user import User, UserRole
from app.schemas.user import Password
from app.services import demo
from app.services import users as users_service
from app.storage.files import get_storage

_password_adapter: TypeAdapter[str] = TypeAdapter(Password)


def _prompt_password() -> str:
    while True:
        password = getpass.getpass("Şifre (en az 10 karakter): ")
        try:
            _password_adapter.validate_python(password)
        except PydanticValidationError as exc:
            print(exc.errors()[0]["msg"].removeprefix("Value error, "), file=sys.stderr)
            continue
        if getpass.getpass("Şifre (tekrar): ") != password:
            print("Şifreler eşleşmiyor", file=sys.stderr)
            continue
        return password


def create_admin(email: str, full_name: str) -> int:
    password = _prompt_password()
    with SessionLocal() as db:
        try:
            user = users_service.create_user(
                db,
                email=email,
                full_name=full_name,
                password=password,
                role=UserRole.ADMIN,
                actor_id=None,
            )
        except ConflictError as exc:
            print(exc.detail, file=sys.stderr)
            return 1
        print(f"Admin oluşturuldu (id={user.id})")
    return 0


def bootstrap_admin() -> int:
    """Kabuk erişimi olmayan barındırmada ilk yöneticiyi ortam değişkenlerinden oluşturur.

    Her açılışta çalışır; bir yönetici zaten varsa hiçbir şey yapmaz, böylece ADMIN_PASSWORD
    sonradan değişse bile mevcut hesaba dokunulmaz.
    """
    email = os.environ.get("ADMIN_EMAIL", "").strip()
    password = os.environ.get("ADMIN_PASSWORD", "")
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.role == UserRole.ADMIN).limit(1)) is not None:
            print("Yönetici zaten var; ilk yönetici kurulumu atlandı.")
            return 0
        if not email or not password:
            print(
                "Henüz yönetici yok: ADMIN_EMAIL ve ADMIN_PASSWORD ortam değişkenlerini "
                "tanımlayın ya da create-admin komutunu kullanın.",
                file=sys.stderr,
            )
            return 0
        try:
            _password_adapter.validate_python(password)
        except PydanticValidationError as exc:
            print(exc.errors()[0]["msg"].removeprefix("Value error, "), file=sys.stderr)
            return 1
        try:
            user = users_service.create_user(
                db,
                email=email,
                full_name="Yönetici",
                password=password,
                role=UserRole.ADMIN,
                actor_id=None,
            )
        except ConflictError as exc:
            print(exc.detail, file=sys.stderr)
            return 1
        print(f"İlk yönetici oluşturuldu (id={user.id})")
    return 0


def _env_flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes"}


def bootstrap_demo() -> int:
    """DEMO_MODE=true ise boş veritabanını demo verisiyle doldurur.

    Disksiz ücretsiz barındırmada veritabanı her yeniden başlatmada sıfırlanır; ziyaretçi her
    seferinde dolu bir uygulama ve paylaşılabilir bir demo hesabı bulsun diye açılışta çalışır.
    """
    if not _env_flag("DEMO_MODE"):
        return 0
    demo_email = os.environ.get("DEMO_EMAIL", "").strip()
    demo_password = os.environ.get("DEMO_PASSWORD", "")
    with SessionLocal() as db:
        if demo_email and demo_password:
            exists = db.scalar(select(User.id).where(User.email == demo_email.lower()))
            if exists is None:
                try:
                    _password_adapter.validate_python(demo_password)
                except PydanticValidationError as exc:
                    print(exc.errors()[0]["msg"].removeprefix("Value error, "), file=sys.stderr)
                    return 1
                user = users_service.create_user(
                    db,
                    email=demo_email,
                    full_name="Demo Kullanıcı",
                    password=demo_password,
                    role=UserRole.RECRUITER,
                    actor_id=None,
                )
                print(f"Demo kullanıcısı oluşturuldu (id={user.id})")
        if db.scalar(select(Job.id).limit(1)) is not None:
            print("Veritabanında ilan var; demo verisi yüklenmedi.")
            return 0
    return seed_demo(20)


def seed_demo(applications: int) -> int:
    with SessionLocal() as db:
        owner = db.scalar(
            select(User).where(User.role == UserRole.ADMIN, User.is_active).order_by(User.id)
        )
        if owner is None:
            print("Önce bir yönetici oluşturun: python -m app.cli create-admin", file=sys.stderr)
            return 1
        result = demo.seed_demo(db, get_storage(), owner_id=owner.id, applications=applications)
    print(
        f"Demo ilanı oluşturuldu (id={result.job_id}), "
        f"{result.application_count} sentetik başvuru eklendi."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    admin_parser = commands.add_parser("create-admin", help="İlk yönetici hesabını oluşturur")
    admin_parser.add_argument("--email", required=True)
    admin_parser.add_argument("--name", default="Yönetici", help="Görünen ad")
    commands.add_parser(
        "bootstrap-admin",
        help="Yönetici yoksa ADMIN_EMAIL/ADMIN_PASSWORD ile oluşturur (canlı ortam açılışı)",
    )
    commands.add_parser(
        "bootstrap-demo",
        help="DEMO_MODE=true ise boş veritabanına demo verisi ve demo hesabı ekler",
    )
    seed_parser = commands.add_parser(
        "seed-demo", help="Demo ilanı ve sentetik başvurular (LLM çağrısı yapmaz)"
    )
    seed_parser.add_argument(
        "--applications",
        type=int,
        default=20,
        help="Başvuru sayısı (performans ölçümü için 500)",
    )

    args = parser.parse_args(argv)
    if args.command == "create-admin":
        return create_admin(args.email, args.name)
    if args.command == "bootstrap-admin":
        return bootstrap_admin()
    if args.command == "bootstrap-demo":
        return bootstrap_demo()
    if args.command == "seed-demo":
        if args.applications < 1:
            parser.error("--applications en az 1 olmalı")
        return seed_demo(args.applications)
    return 2


if __name__ == "__main__":
    sys.exit(main())
