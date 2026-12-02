export type UserRole = "admin" | "member";

export interface User {
  id: number;
  /** Misafirde (hesapsız çalışma alanı) e-posta yoktur. */
  email: string | null;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  is_guest: boolean;
  created_at: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface UserCreate {
  email: string;
  full_name: string;
  password: string;
  role: UserRole;
}

export interface UserUpdate {
  full_name?: string;
  role?: UserRole;
  is_active?: boolean;
  password?: string;
}

export interface RegisterRequest {
  email: string;
  full_name: string;
  password: string;
}

/** Düz erişim anahtarı yalnızca oluşturulduğu yanıtta bir kez gelir. */
export interface GuestSession {
  user: User;
  access_key: string;
}

export interface AccessKeyOut {
  access_key: string;
}
