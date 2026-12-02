import { screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  adminUser,
  jsonResponse,
  mockApi,
  recruiterUser,
  renderRoute,
  guestUser,
} from "./testUtils.tsx";
import type { User } from "../types/user.ts";

function mockSession(user: User | null) {
  mockApi((_method, path) => {
    if (path === "/auth/me") {
      return user ? jsonResponse(200, user) : jsonResponse(401, { detail: "x" });
    }
    if (path === "/users") return jsonResponse(200, [adminUser, recruiterUser]);
    if (path === "/cv-checks") return jsonResponse(200, []);
    if (path === "/jobs") return jsonResponse(200, []);
    return undefined;
  });
}

describe("rota korumaları", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("oturumsuz kullanıcıyı korumalı sayfadan ana sayfaya yönlendirir", async () => {
    mockSession(null);
    const router = renderRoute("/jobs");

    expect(await screen.findByRole("button", { name: /Adayları değerlendir/ })).toBeVisible();
    expect(router.state.location.pathname).toBe("/");
  });

  it("kök yol kullanıcı için ana sayfayı gösterir", async () => {
    mockSession(recruiterUser);
    const router = renderRoute("/");

    expect(await screen.findByRole("button", { name: /CV'mi geliştir/ })).toBeVisible();
    expect(router.state.location.pathname).toBe("/");
  });

  it("kullanıcı menüsünde ilanlar ve değerlendirmeler birlikte görünür", async () => {
    mockSession(recruiterUser);
    renderRoute("/jobs");

    expect(await screen.findByRole("heading", { name: "İlanlar" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "İlanlar" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "CV Değerlendirmelerim" })).toBeInTheDocument();
  });

  it("kullanıcı değerlendirmeler sayfasını açar", async () => {
    mockSession(recruiterUser);
    const router = renderRoute("/cv-checks");

    expect(await screen.findByRole("heading", { name: "CV Değerlendirmelerim" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/cv-checks");
  });

  it("admin olmayanı /users sayfasından ana sayfaya yönlendirir ve menüde göstermez", async () => {
    mockSession(recruiterUser);
    const router = renderRoute("/users");

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/");
    });
    expect(screen.queryByRole("link", { name: "Kullanıcılar" })).not.toBeInTheDocument();
  });

  it("admin kullanıcılar sayfasını görür", async () => {
    mockSession(adminUser);
    renderRoute("/users");

    expect(await screen.findByRole("heading", { name: "Kullanıcılar" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Kullanıcılar" })).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Mehmet Uzman")).toBeInTheDocument();
    });
  });

  it("admini /jobs sayfasından kullanıcılara yönlendirir ve menüde İlanlar göstermez", async () => {
    mockSession(adminUser);
    const router = renderRoute("/jobs");

    expect(await screen.findByRole("heading", { name: "Kullanıcılar" })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/users");
    expect(screen.queryByRole("link", { name: "İlanlar" })).not.toBeInTheDocument();
  });

  it("admini /cv-checks ve /applications/1 sayfalarından kullanıcılara yönlendirir", async () => {
    mockSession(adminUser);
    const router = renderRoute("/cv-checks");

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/users");
    });
    await router.navigate("/applications/1");
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/users");
    });
  });

  it("kök yolu admin için kullanıcılara yönlendirir", async () => {
    mockSession(adminUser);
    const router = renderRoute("/");

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/users");
    });
  });

  it("hesaplı kullanıcı /login'e gelirse ana sayfaya gider", async () => {
    mockSession(recruiterUser);
    const router = renderRoute("/login");

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/");
    });
  });

  it("misafir giriş sayfasını açabilir", async () => {
    mockSession(guestUser);
    const router = renderRoute("/login");

    expect(await screen.findByRole("heading", { name: "Giriş yap" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/login");
  });

  it("bilinmeyen adres oturumsuzken ana sayfaya gider", async () => {
    mockSession(null);
    const router = renderRoute("/yok-boyle-bir-sayfa");

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/");
    });
  });
});
