from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class DemoAccountOut(BaseModel):
    """Herkese açık demo kurulumunda giriş sayfasında gösterilen paylaşımlı hesap."""

    email: str
    password: str
