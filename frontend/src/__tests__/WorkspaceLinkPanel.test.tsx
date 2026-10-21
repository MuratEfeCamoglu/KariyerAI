import { fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { guestUser, jsonResponse, mockApi, recruiterUser, renderRoute } from "./testUtils.tsx";
import type { User } from "../types/user.ts";

const WARNING =
  "Bu bağlantıyı bilen herkes çalışma alanına girer. Hesapsız çalışma alanları 30 gün kullanılmazsa silinir.";

function mockSession(user: User) {
  return mockApi((method, path) => {
    if (path === "/auth/me") return jsonResponse(200, user);
    if (path === "/jobs") return jsonResponse(200, []);
    if (method === "POST" && path === "/auth/access-key/rotate") {
      return jsonResponse(200, { access_key: "yeni-anahtar" });
    }
    return undefined;
  });
}

function stubClipboard(writeText: (text: string) => Promise<void>) {
  const writeTextMock = vi.fn(writeText);
  Object.defineProperty(navigator, "clipboard", {
    value: { writeText: writeTextMock },
    configurable: true,
  });
  return writeTextMock;
}

describe("WorkspaceLinkPanel", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("misafirde uyarıyı ve hesap aç bağlantısını gösterir, çıkış düğmesi göstermez", async () => {
    mockSession(guestUser);
    renderRoute("/jobs");

    expect(await screen.findByText(WARNING)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Hesap aç" })).toHaveAttribute("href", "/register");
    expect(screen.queryByRole("button", { name: "Çıkış yap" })).not.toBeInTheDocument();
  });

  it("kopyala yeni bağlantı üretir ve panoya yazar", async () => {
    const fetchMock = mockSession(guestUser);
    const writeText = stubClipboard(() => Promise.resolve());
    renderRoute("/jobs");

    fireEvent.click(await screen.findByRole("button", { name: /Bağlantıyı kopyala/ }));

    expect(await screen.findByText("Kopyalandı")).toBeInTheDocument();
    expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/baglanti/yeni-anahtar`);
    expect(
      fetchMock.mock.calls.filter(([url]) => url === "/api/auth/access-key/rotate"),
    ).toHaveLength(1);
  });

  it("pano kullanılamazsa bağlantıyı elle kopyalamak için gösterir", async () => {
    mockSession(guestUser);
    stubClipboard(() => Promise.reject(new Error("izin yok")));
    renderRoute("/jobs");

    fireEvent.click(await screen.findByRole("button", { name: /Bağlantıyı kopyala/ }));

    expect(await screen.findByLabelText("Çalışma alanı bağlantın")).toHaveValue(
      `${window.location.origin}/baglanti/yeni-anahtar`,
    );
  });

  it("hesaplı kullanıcıda panel yerine çıkış düğmesi görünür", async () => {
    mockSession(recruiterUser);
    renderRoute("/jobs");

    expect(await screen.findByRole("button", { name: "Çıkış yap" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Bağlantıyı kopyala/ })).not.toBeInTheDocument();
  });
});
