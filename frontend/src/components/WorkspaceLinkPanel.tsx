import { Check, Link2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { ApiError } from "../api/client.ts";
import { useRotateAccessKey } from "../hooks/useAuth.ts";
import { GUEST_LINK_WARNING } from "../lib/constants.ts";

/**
 * Misafirin başka cihazdan dönebilmesi için gizli bağlantı. Düz anahtar sunucuda saklanmadığından
 * her kopyalama yeni bağlantı üretir; eskisi geçersiz olur.
 */
export function WorkspaceLinkPanel() {
  const rotate = useRotateAccessKey();
  const [copied, setCopied] = useState(false);
  // Pano izni yoksa (ör. HTTPS olmayan adres) bağlantı elle kopyalanmak üzere gösterilir.
  const [manualLink, setManualLink] = useState<string | null>(null);

  const handleCopy = () => {
    setCopied(false);
    rotate.mutate(undefined, {
      onSuccess: ({ access_key }) => {
        // Anahtar # kısmında: tarayıcı onu sunucuya göndermez, erişim loglarına düşmez.
        const link = `${window.location.origin}/baglanti#${access_key}`;
        navigator.clipboard.writeText(link).then(
          () => {
            setManualLink(null);
            setCopied(true);
          },
          () => {
            setManualLink(link);
          },
        );
      },
    });
  };

  return (
    <div className="mb-2 rounded-md bg-fill-muted p-2 xl:p-3">
      <p className="mb-2 hidden text-sm font-medium text-ink xl:block">Çalışma alanın</p>
      <button
        type="button"
        onClick={handleCopy}
        disabled={rotate.isPending}
        title="Bağlantıyı kopyala"
        className="flex h-9 w-full items-center justify-center gap-2 rounded-md border border-line-strong bg-surface px-2 text-sm font-medium text-ink hover:bg-canvas focus-visible:outline-2 focus-visible:outline-accent-500 disabled:opacity-50"
      >
        {copied ? (
          <Check size={16} strokeWidth={1.75} aria-hidden="true" className="text-accent-700" />
        ) : (
          <Link2 size={16} strokeWidth={1.75} aria-hidden="true" />
        )}
        <span className="hidden xl:inline">Bağlantıyı kopyala</span>
      </button>
      {copied && (
        <p role="status" className="mt-1 hidden text-xs text-ink-muted xl:block">
          Kopyalandı
        </p>
      )}
      {manualLink && (
        <label className="mt-2 block text-xs text-ink-muted">
          Çalışma alanı bağlantın
          <input
            readOnly
            value={manualLink}
            onFocus={(event) => {
              event.target.select();
            }}
            className="mt-1 h-8 w-full rounded-md border border-line-strong bg-surface px-2 text-xs text-ink"
          />
        </label>
      )}
      {rotate.error && (
        <p role="alert" className="mt-1 text-xs text-danger">
          {rotate.error instanceof ApiError ? rotate.error.message : "Bağlantı oluşturulamadı."}
        </p>
      )}
      <p className="mt-2 hidden text-xs text-ink-subtle xl:block">{GUEST_LINK_WARNING}</p>
      <Link
        to="/register"
        className="mt-2 hidden text-sm font-medium text-accent-700 hover:underline xl:inline-block"
      >
        Hesap aç
      </Link>
    </div>
  );
}
