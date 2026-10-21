import { screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { guestUser, jsonResponse, mockApi, renderRoute, requestBody } from "./testUtils.tsx";

describe("AccessLinkPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("geçerli bağlantıyla oturum açar ve ana sayfaya gider", async () => {
    const fetchMock = mockApi((method, path) => {
      if (path === "/auth/me") return jsonResponse(401, { detail: "x" });
      if (method === "POST" && path === "/auth/access-key") return jsonResponse(200, guestUser);
      return undefined;
    });
    const router = renderRoute("/baglanti/gizli-anahtar");

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/");
    });
    const calls = fetchMock.mock.calls.filter(([url]) => url === "/api/auth/access-key");
    expect(calls).toHaveLength(1);
    expect(requestBody(calls[0]?.[1])).toEqual({ access_key: "gizli-anahtar" });
  });

  it("anahtarı adresin # kısmından okur", async () => {
    const fetchMock = mockApi((method, path) => {
      if (path === "/auth/me") return jsonResponse(401, { detail: "x" });
      if (method === "POST" && path === "/auth/access-key") return jsonResponse(200, guestUser);
      return undefined;
    });
    const router = renderRoute("/baglanti#hash-anahtar");

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/");
    });
    const calls = fetchMock.mock.calls.filter(([url]) => url === "/api/auth/access-key");
    expect(requestBody(calls[0]?.[1])).toEqual({ access_key: "hash-anahtar" });
  });

  it("geçersiz bağlantıda mesaj ve ana sayfa bağlantısı gösterir", async () => {
    mockApi((method, path) => {
      if (path === "/auth/me") return jsonResponse(401, { detail: "x" });
      if (method === "POST" && path === "/auth/access-key") {
        return jsonResponse(401, { detail: "Bağlantı geçersiz ya da yenilenmiş" });
      }
      return undefined;
    });
    renderRoute("/baglanti/eski-anahtar");

    expect(await screen.findByText("Bağlantı geçersiz ya da yenilenmiş")).toBeVisible();
    expect(screen.getByRole("link", { name: "Ana sayfaya dön" })).toHaveAttribute("href", "/");
  });
});
