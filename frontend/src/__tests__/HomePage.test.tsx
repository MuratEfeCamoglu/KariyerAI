import { fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { guestUser, jsonResponse, mockApi, recruiterUser, renderRoute } from "./testUtils.tsx";
import type { User } from "../types/user.ts";

function mockHome(user: User | null) {
  return mockApi((method, path) => {
    if (path === "/auth/me") {
      return user ? jsonResponse(200, user) : jsonResponse(401, { detail: "x" });
    }
    if (method === "POST" && path === "/auth/guest") {
      return jsonResponse(201, { user: guestUser, access_key: "gizli-anahtar" });
    }
    if (path === "/jobs") return jsonResponse(200, []);
    if (path === "/cv-checks") return jsonResponse(200, []);
    return undefined;
  });
}

function guestCalls(fetchMock: ReturnType<typeof mockApi>) {
  return fetchMock.mock.calls.filter(([url]) => url === "/api/auth/guest");
}

describe("HomePage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("oturumsuz kullanıcıya iki girişi, giriş/hesap bağlantılarını ve saklama notunu gösterir", async () => {
    mockHome(null);
    renderRoute("/");

    expect(await screen.findByRole("button", { name: /Adayları değerlendir/ })).toBeVisible();
    expect(screen.getByRole("button", { name: /CV'mi geliştir/ })).toBeVisible();
    expect(screen.getByRole("link", { name: "Giriş yap" })).toHaveAttribute("href", "/login");
    expect(screen.getByRole("link", { name: "Hesap aç" })).toHaveAttribute("href", "/register");
    expect(
      screen.getByText(
        "Yüklediğin CV'ler yalnızca senin çalışma alanında tutulur; 30 gün kullanılmayan hesapsız çalışma alanları silinir.",
      ),
    ).toBeVisible();
  });

  it("misafire de giriş yap ve hesap aç bağlantılarını gösterir", async () => {
    mockHome(guestUser);
    renderRoute("/");

    expect(await screen.findByRole("link", { name: "Giriş yap" })).toHaveAttribute(
      "href",
      "/login",
    );
    expect(screen.getByRole("link", { name: "Hesap aç" })).toHaveAttribute("href", "/register");
  });

  it("oturumsuzken Adayları değerlendir misafir açar ve ilanlara gider", async () => {
    const fetchMock = mockHome(null);
    const router = renderRoute("/");

    fireEvent.click(await screen.findByRole("button", { name: /Adayları değerlendir/ }));

    expect(await screen.findByRole("heading", { name: "İlanlar" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/jobs");
    expect(guestCalls(fetchMock)).toHaveLength(1);
  });

  it("oturumsuzken CV'mi geliştir misafir açar ve değerlendirmelere gider", async () => {
    mockHome(null);
    const router = renderRoute("/");

    fireEvent.click(await screen.findByRole("button", { name: /CV'mi geliştir/ }));

    expect(await screen.findByRole("heading", { name: "CV Değerlendirmelerim" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/cv-checks");
  });

  it("oturum varken misafir açmadan hedefe gider", async () => {
    const fetchMock = mockHome(recruiterUser);
    const router = renderRoute("/");

    fireEvent.click(await screen.findByRole("button", { name: /Adayları değerlendir/ }));

    expect(await screen.findByRole("heading", { name: "İlanlar" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/jobs");
    expect(guestCalls(fetchMock)).toHaveLength(0);
  });

  it("misafir açılamazsa sunucu mesajını gösterir", async () => {
    mockApi((method, path) => {
      if (path === "/auth/me") return jsonResponse(401, { detail: "x" });
      if (method === "POST" && path === "/auth/guest") {
        return jsonResponse(429, { detail: "Bu ağdan çok fazla çalışma alanı açıldı." });
      }
      return undefined;
    });
    renderRoute("/");

    fireEvent.click(await screen.findByRole("button", { name: /CV'mi geliştir/ }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Bu ağdan çok fazla çalışma alanı açıldı.",
    );
  });
});
