from pydantic import BaseModel, EmailStr

from app.schemas.user import FullName, Password, UserOut


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    """Herkese açık kayıt; hesap her zaman `member` açılır.

    Rol ya da eski `account_type` gibi fazla alanlar yok sayılır; admin bu yoldan açılamaz.
    """

    email: EmailStr
    full_name: FullName
    password: Password


class AccessKeyLogin(BaseModel):
    # Gizli bağlantı URL'de değil gövdede gelir; sunucu loglarına düşmesin.
    access_key: str


class AccessKeyOut(BaseModel):
    access_key: str


class GuestSession(BaseModel):
    """Düz erişim anahtarı yalnızca bu yanıtta (ve yenilemede) bir kez döner."""

    user: UserOut
    access_key: str
