from pydantic import BaseModel, EmailStr

from app.schemas.user import FullName, Password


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
