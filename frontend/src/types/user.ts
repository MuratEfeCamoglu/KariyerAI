export type UserRole = "admin" | "recruiter";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

/** Herkese açık demo kurulumunda giriş sayfasında paylaşılan İK uzmanı hesabı. */
export interface DemoAccount {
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
