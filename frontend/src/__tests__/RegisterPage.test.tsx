import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  guestUser,
  jsonResponse,
  mockApi,
  recruiterUser,
  renderRoute,
  requestBody,
  seekerUser,
} from "./testUtils.tsx";

function fillAndSubmit() {
  fireEvent.change(screen.getByLabelText("Ad soyad"), { target: { value: "Can Aday" } });
  fireEvent.change(screen.getByLabelText("E-posta"), { target: { value: "aday@example.com" } });
  fireEvent.change(screen.getByLabelText("Şifre"), { target: { value: "aday-sifresi-123" } });
  fireEvent.click(screen.getByRole("button", { name: "Hesap oluştur" }));
}

describe("RegisterPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("kayıt sonrası ana sayfaya gider ve hesap türü göndermez", async () => {
    let registered = false;
    const fetchMock = mockApi((method, path) => {
      if (path === "/auth/me") {
        return registered ? jsonResponse(200, seekerUser) : jsonResponse(401, { detail: "x" });
      }
      if (method === "POST" && path === "/auth/register") {
        registered = true;
        return jsonResponse(201, seekerUser);
      }
      return undefined;
    });
    const router = renderRoute("/register");
    await screen.findByRole("heading", { name: "Hesap aç" });
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();

    fillAndSubmit();

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/");
    });
    const call = fetchMock.mock.calls.find(([url]) => url === "/api/auth/register");
    expect(requestBody(call?.[1])).toEqual({
      full_name: "Can Aday",
      email: "aday@example.com",
      password: "aday-sifresi-123",
    });
  });

  it("misafir oturumunda çalışma alanının korunacağını söyler", async () => {
    mockApi((_method, path) => (path === "/auth/me" ? jsonResponse(200, guestUser) : undefined));
    const router = renderRoute("/register");

    expect(
      await screen.findByRole("heading", { name: "Hesap aç — çalışma alanın korunur" }),
    ).toBeVisible();
    expect(router.state.location.pathname).toBe("/register");
  });

  it("hesaplı kullanıcıyı ana sayfaya yönlendirir", async () => {
    mockApi((_method, path) =>
      path === "/auth/me" ? jsonResponse(200, recruiterUser) : undefined,
    );
    const router = renderRoute("/register");

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/");
    });
  });

  it("kayıtlı e-postada sunucu mesajını gösterir", async () => {
    mockApi((method, path) => {
      if (path === "/auth/me") return jsonResponse(401, { detail: "x" });
      if (method === "POST" && path === "/auth/register") {
        return jsonResponse(409, { detail: "Bu e-posta adresiyle bir kullanıcı zaten var" });
      }
      return undefined;
    });
    renderRoute("/register");
    await screen.findByRole("heading", { name: "Hesap aç" });

    fillAndSubmit();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Bu e-posta adresiyle bir kullanıcı zaten var",
    );
  });

  it("kısa şifre hatasını alanın altında gösterir", async () => {
    mockApi((method, path) => {
      if (path === "/auth/me") return jsonResponse(401, { detail: "x" });
      if (method === "POST" && path === "/auth/register") {
        return jsonResponse(422, {
          detail: [{ loc: ["body", "password"], msg: "Şifre en az 10 karakter olmalı" }],
        });
      }
      return undefined;
    });
    renderRoute("/register");
    await screen.findByRole("heading", { name: "Hesap aç" });

    fillAndSubmit();

    await waitFor(() => {
      expect(screen.getByText("Şifre en az 10 karakter olmalı")).toBeInTheDocument();
    });
  });

  it("giriş sayfasında kayıt bağlantısı vardır", async () => {
    mockApi((_method, path) =>
      path === "/auth/me" ? jsonResponse(401, { detail: "x" }) : undefined,
    );
    renderRoute("/login");

    expect(await screen.findByRole("link", { name: "Kayıt ol" })).toHaveAttribute(
      "href",
      "/register",
    );
  });
});
