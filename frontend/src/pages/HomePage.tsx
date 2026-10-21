import { ArrowRight, Briefcase, FileSearch, LoaderCircle, type LucideIcon } from "lucide-react";
import { Link, Navigate, useNavigate } from "react-router";

import { ApiError } from "../api/client.ts";
import { useCurrentUser, useStartGuest } from "../hooks/useAuth.ts";
import { GUEST_RETENTION_NOTE, homePathFor } from "../lib/constants.ts";

interface Entry {
  to: string;
  title: string;
  description: string;
  icon: LucideIcon;
}

const ENTRIES: Entry[] = [
  {
    to: "/cv-checks",
    title: "CV'mi geliştir",
    description:
      "CV'ni hedeflediğin işin kriterlerine göre değerlendir; eksiklerini ve güçlü yanlarını kanıtıyla gör.",
    icon: FileSearch,
  },
  {
    to: "/jobs",
    title: "Adayları değerlendir",
    description:
      "İlan aç, CV'leri yükle; adaylar gerekçeli bir uyum puanıyla sıralansın. Karar her zaman sende.",
    icon: Briefcase,
  },
];

/** Herkese açık giriş: kayıt zorunlu değil, ilk tıklamada misafir çalışma alanı açılır. */
export function HomePage() {
  const { data: user, isPending } = useCurrentUser();
  const startGuest = useStartGuest();
  const navigate = useNavigate();

  if (isPending) {
    return (
      <div className="flex min-h-screen items-center justify-center" role="status">
        <LoaderCircle size={24} strokeWidth={1.75} className="animate-spin text-ink-subtle" />
        <span className="sr-only">Yükleniyor</span>
      </div>
    );
  }
  if (user?.role === "admin") {
    return <Navigate to={homePathFor(user.role)} replace />;
  }

  const open = (to: string) => {
    if (user) {
      void navigate(to);
      return;
    }
    startGuest.mutate(undefined, {
      onSuccess: () => {
        void navigate(to);
      },
    });
  };

  const errorMessage = startGuest.error
    ? startGuest.error instanceof ApiError
      ? startGuest.error.message
      : "Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin."
    : null;
  const hasAccount = user !== null && user !== undefined && !user.is_guest;

  return (
    <div className="flex min-h-screen flex-col bg-canvas">
      <header className="flex h-16 items-center justify-between px-6 lg:px-12">
        <span className="text-lg font-semibold text-brand-700">KariyerAI</span>
        {!hasAccount && (
          <nav aria-label="Hesap" className="flex items-center gap-2 text-sm font-medium">
            {!user && (
              <Link
                to="/login"
                className="rounded-md px-3 py-2 text-ink-muted hover:bg-fill-muted hover:text-ink"
              >
                Giriş yap
              </Link>
            )}
            <Link
              to="/register"
              className="rounded-md border border-line-strong bg-surface px-3 py-2 text-ink hover:bg-fill-muted"
            >
              Hesap aç
            </Link>
          </nav>
        )}
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center px-6 py-12">
        <h1 className="max-w-2xl text-3xl font-semibold text-ink lg:text-4xl">
          CV değerlendirmede kanıtlı, tutarlı öneriler
        </h1>
        <p className="mt-4 max-w-2xl text-base text-ink-muted">
          Kayıt olmadan başla. Çalışma alanın bu tarayıcıda açılır; istersen gizli bağlantıyla başka
          cihazdan dönersin ya da hesap açıp kalıcı hale getirirsin.
        </p>

        {errorMessage && (
          <div
            role="alert"
            className="mt-6 max-w-2xl rounded-md border border-danger/20 bg-danger-bg px-3 py-2 text-sm text-danger"
          >
            {errorMessage}
          </div>
        )}

        <div className="mt-10 grid gap-4 md:grid-cols-2">
          {ENTRIES.map(({ to, title, description, icon: Icon }) => (
            <button
              key={to}
              type="button"
              disabled={startGuest.isPending}
              onClick={() => {
                open(to);
              }}
              className="group flex flex-col items-start rounded-lg border border-line bg-surface p-6 text-left shadow-xs transition-colors hover:border-brand-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-500 disabled:cursor-wait disabled:opacity-70"
            >
              <span className="flex size-10 items-center justify-center rounded-md bg-brand-50 text-brand-700">
                <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
              </span>
              <span className="mt-4 flex items-center gap-2 text-lg font-semibold text-ink">
                {title}
                <ArrowRight
                  size={18}
                  strokeWidth={1.75}
                  aria-hidden="true"
                  className="text-ink-subtle transition-transform group-hover:translate-x-0.5 group-hover:text-brand-700"
                />
              </span>
              <span className="mt-2 text-sm text-ink-muted">{description}</span>
            </button>
          ))}
        </div>

        <p className="mt-8 max-w-2xl text-sm text-ink-subtle">{GUEST_RETENTION_NOTE}</p>
        <p className="mt-2 max-w-2xl text-sm text-ink-subtle">
          AI çıktısı öneridir; kanıtı doğrulanamayan kalem karşılanmamış sayılır.
        </p>
      </main>
    </div>
  );
}
