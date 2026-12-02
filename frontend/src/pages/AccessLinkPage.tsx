import { LoaderCircle } from "lucide-react";
import { useEffect, useRef } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";

import { ApiError } from "../api/client.ts";
import { useAccessKeyLogin } from "../hooks/useAuth.ts";

/** `/baglanti#<anahtar>` (eski biçim `/baglanti/:key`): gizli bağlantıyla başka cihazdan giriş. */
export function AccessLinkPage() {
  const { key: pathKey } = useParams();
  const { hash } = useLocation();
  const key = hash.length > 1 ? decodeURIComponent(hash.slice(1)) : (pathKey ?? "");
  const accessKeyLogin = useAccessKeyLogin();
  const navigate = useNavigate();
  const { mutate } = accessKeyLogin;
  // StrictMode efekti iki kez çalıştırır; anahtar bir kez gönderilmeli (başarısızlık sayacı).
  const sent = useRef(false);

  useEffect(() => {
    if (sent.current) {
      return;
    }
    sent.current = true;
    mutate(key, {
      onSuccess: () => {
        // replace: anahtar tarayıcı geçmişinde kalmasın.
        void navigate("/", { replace: true });
      },
    });
  }, [key, mutate, navigate]);

  if (!accessKeyLogin.isError) {
    return (
      <div className="flex min-h-screen items-center justify-center" role="status">
        <LoaderCircle size={24} strokeWidth={1.75} className="animate-spin text-ink-subtle" />
        <span className="sr-only">Çalışma alanı açılıyor</span>
      </div>
    );
  }

  const message =
    accessKeyLogin.error instanceof ApiError
      ? accessKeyLogin.error.message
      : "Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin.";

  return (
    <main className="flex min-h-screen items-center justify-center bg-canvas p-8">
      <div className="w-full max-w-sm">
        <p className="text-lg font-semibold text-brand-700">KariyerAI</p>
        <h1 className="mt-6 text-2xl font-semibold text-ink">Çalışma alanı açılamadı</h1>
        <p className="mt-2 text-sm text-ink-muted">{message}</p>
        <p className="mt-6 text-sm">
          <Link to="/" className="font-medium text-accent-700 hover:underline">
            Ana sayfaya dön
          </Link>
        </p>
      </div>
    </main>
  );
}
