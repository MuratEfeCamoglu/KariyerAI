import type {
  AccessKeyOut,
  GuestSession,
  LoginRequest,
  RegisterRequest,
  User,
} from "../types/user.ts";
import { ApiError, apiFetch } from "./client.ts";

export function login(body: LoginRequest): Promise<User> {
  return apiFetch<User>("/auth/login", { method: "POST", body: JSON.stringify(body) });
}

export function register(body: RegisterRequest): Promise<User> {
  return apiFetch<User>("/auth/register", { method: "POST", body: JSON.stringify(body) });
}

export function startGuest(): Promise<GuestSession> {
  return apiFetch<GuestSession>("/auth/guest", { method: "POST" });
}

/** Anahtar URL'de değil gövdede gider; sunucu loglarına düşmesin. */
export function loginWithAccessKey(accessKey: string): Promise<User> {
  return apiFetch<User>("/auth/access-key", {
    method: "POST",
    body: JSON.stringify({ access_key: accessKey }),
  });
}

export function rotateAccessKey(): Promise<AccessKeyOut> {
  return apiFetch<AccessKeyOut>("/auth/access-key/rotate", { method: "POST" });
}

export function logout(): Promise<void> {
  return apiFetch<undefined>("/auth/logout", { method: "POST" });
}

/** Oturum yoksa `null` döner; 401 burada hata değil, "giriş yapılmamış" bilgisidir. */
export async function getMe(): Promise<User | null> {
  try {
    return await apiFetch<User>("/auth/me");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }
}
