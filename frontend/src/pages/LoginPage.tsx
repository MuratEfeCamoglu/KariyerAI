import { useState, type SubmitEvent } from "react";
import { Navigate, useLocation } from "react-router";

import { ApiError } from "../api/client.ts";
import { Button } from "../components/Button.tsx";
import { TextField } from "../components/TextField.tsx";
import { useCurrentUser, useDemoAccount, useLogin } from "../hooks/useAuth.ts";

function redirectTarget(state: unknown): string {
  if (typeof state === "object" && state !== null && "from" in state) {
    const { from } = state;
    if (typeof from === "string" && from.startsWith("/") && from !== "/login") {
      return from;
    }
  }
  return "/jobs";
}

export function LoginPage() {
  const { data: user } = useCurrentUser();
  const login = useLogin();
  const { data: demoAccount } = useDemoAccount();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  if (user) {
    return <Navigate to={redirectTarget(location.state)} replace />;
  }

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    login.mutate({ email: email.trim(), password });
  };

  const errorMessage =
    login.error instanceof ApiError && login.error.status !== 422
      ? login.error.message
      : login.error
        ? "E-posta veya şifre hatalı"
        : null;

  return (
    <main className="flex min-h-screen bg-canvas">
      <section className="hidden w-1/2 flex-col justify-between bg-brand-700 p-12 text-white lg:flex">
        <p className="text-xl font-semibold">KariyerAI</p>
        <div>
          <h2 className="text-3xl font-semibold">CV değerlendirmede kanıtlı, tutarlı öneriler</h2>
          <p className="mt-4 max-w-md text-base text-brand-100">
            Adaylar ilan kriterlerine göre gerekçeli bir uyum puanıyla sıralanır. Son karar her
            zaman İK uzmanınındır.
          </p>
        </div>
        <p className="text-sm text-brand-100">Yalnızca şirket içi kullanım içindir.</p>
      </section>

      <section className="flex flex-1 items-center justify-center p-8">
        <div className="w-full max-w-sm">
          <h1 className="text-2xl font-semibold text-ink">Giriş yap</h1>
          <p className="mt-1 text-sm text-ink-muted">KariyerAI hesabınızla devam edin.</p>

          {demoAccount && (
            <section
              aria-labelledby="demo-account-title"
              className="mt-6 rounded-md border border-brand-100 bg-brand-50 p-4 text-sm"
            >
              <h2 id="demo-account-title" className="font-semibold text-ink">
                Demo hesabı
              </h2>
              <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-ink-muted">
                <dt>E-posta</dt>
                <dd className="font-medium break-all text-ink">{demoAccount.email}</dd>
                <dt>Şifre</dt>
                <dd className="font-medium break-all text-ink">{demoAccount.password}</dd>
              </dl>
              <p className="mt-2 text-ink-subtle">
                Yalnızca uydurma (örnek) CV yükleyin. Veriler düzenli olarak sıfırlanır.
              </p>
              <Button
                variant="secondary"
                size="sm"
                className="mt-3"
                onClick={() => {
                  setEmail(demoAccount.email);
                  setPassword(demoAccount.password);
                }}
              >
                Bilgileri forma doldur
              </Button>
            </section>
          )}

          <form className="mt-8 space-y-4" onSubmit={handleSubmit} noValidate>
            {errorMessage && (
              <div
                role="alert"
                className="rounded-md border border-danger/20 bg-danger-bg px-3 py-2 text-sm text-danger"
              >
                {errorMessage}
              </div>
            )}
            <TextField
              label="E-posta"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(event) => {
                setEmail(event.target.value);
              }}
            />
            <TextField
              label="Şifre"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => {
                setPassword(event.target.value);
              }}
            />
            <Button
              type="submit"
              className="w-full"
              loading={login.isPending}
              disabled={email.trim() === "" || password === ""}
            >
              Giriş yap
            </Button>
          </form>

          <p className="mt-6 text-sm text-ink-subtle">
            Şifrenizi mi unuttunuz? Yöneticinize başvurun.
          </p>
        </div>
      </section>
    </main>
  );
}
