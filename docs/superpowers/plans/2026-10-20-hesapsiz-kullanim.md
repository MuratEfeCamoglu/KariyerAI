# Hesapsız Kullanım Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Siteyi açan herkes kayıt olmadan, misafir çalışma alanıyla iki tarafı da kullanır; gizli bağlantıyla başka cihazdan döner; isterse hesap açar; admin onayı kalkar.

**Architecture:** Misafir = `users` satırı (`email IS NULL`, erişim anahtarı özeti); `recruiter`/`seeker` → tek `member` rolü ve `MemberUser` bağımlılığı; sahiplik ilişkileri değişmez. IP başına bellek içi sınırlar ve 30 günlük misafir temizliği.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic (SQLite), pytest; React 19, TanStack Query 5, React Router 7, Vitest.

**Spec:** `docs/superpowers/specs/2026-10-20-hesapsiz-kullanim-design.md`

## Global Constraints

- Dal: `feat/hesapsiz-kullanim` (`feat/coklu-isveren` b799d41 üstünde). Push/PR yalnızca kullanıcı onayıyla.
- Roller: `admin | member`. Misafir = `email IS NULL`; `UserOut.is_guest`.
- Erişim anahtarı `secrets.token_urlsafe(32)`, DB'de yalnızca SHA-256 (`access_key_hash`, CHAR(64) UNIQUE); düz anahtar asla loglanmaz/audit'e girmez/DB'ye yazılmaz.
- Süreler/sınırlar: misafir cookie+JWT 30 gün (1 günden eskiyse yenilenir), hesap 8 saat; `last_seen_at` 1 saatten eskiyse yazılır; misafir açma IP/saat 10; CV yükleme IP/24 saat 200 dosya; değerlendirme IP/24 saat 20; misafir saklama 30 gün; temizlik açılışta + 6 saatte bir.
- Mesajlar birebir: "Zaten bir oturumunuz var" (409), "Bağlantı geçersiz ya da yenilenmiş" (401), "Bu ağdan bugün çok fazla istek geldi. Lütfen yarın tekrar deneyin." (429), "Verisi olan kullanıcı yönetici yapılamaz; önce ilanları aktarın (transfer-jobs)" (409), "Bu bağlantıyı bilen herkes çalışma alanına girer. Hesapsız çalışma alanları 30 gün kullanılmazsa silinir.", "Yüklediğin CV'ler yalnızca senin çalışma alanında tutulur; 30 gün kullanılmayan hesapsız çalışma alanları silinir."
- Başkasının kaydı = hiç olmayan kayıt (aynı 404). Admin member uçlarında 403.
- Testler `LLM_PROVIDER=fake`; yeni bağımlılık yok. Loglarda yalnızca id.
- Commit: Conventional Commits, Türkçe, sonunda `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. Dolu veritabanında (kullanıcıya bağlı ilan, denetim kaydı, değerlendirme) migration upgrade/downgrade — `foreign_keys=OFF` gerçekten etkili mi. Task 1 testi.
2. Misafir A'nın misafir B'nin ilanına/değerlendirmesine/CV dosyasına erişimi → 404. Task 2 testi.
3. Rotate sonrası eski anahtar → 401; hesaba dönüşen kullanıcının eski anahtarı → 401. Task 2 testi.
4. Temizlik: adayı, dosyası, değerlendirmesi olan eski misafir silinirken FK hatası olmaması; hesaplı kullanıcı ve yeni misafir dokunulmaz. Task 3 testi.
5. Oturumsuz kullanıcının `/jobs` derin bağlantısı → `/` (döngüsüz). Task 4 testi.

---

### Task 1: Rol birleştirme, misafir sütunları, admin onayının kaldırılması (backend)

**Files:** `app/models/user.py`, `alembic/env.py`, yeni migration, `app/core/deps.py`, `app/api/*.py` (Recruiter/Seeker → Member), `app/services/users.py`, `app/services/auth.py`, `app/api/users.py`, `app/api/auth.py`, `app/schemas/user.py`, `app/schemas/auth.py`, `app/cli.py` (rol kontrolleri), testler (`conftest.py`, `test_users.py`, `test_register.py`, `test_auth.py`, `test_seeker_access.py`, `test_migrations.py`, `test_cli.py` vb.).

**Interfaces — Produces:**
- `UserRole = admin | member`; `User.email: str | None`, `password_hash: str | None`, `access_key_hash: str | None`, `last_seen_at: datetime | None`; `is_approved` yok. `User.is_guest` property (`email is None`).
- `require_member` / `MemberUser` (yalnızca `member`); `RecruiterUser`, `SeekerUser`, `require_recruiter`, `require_seeker` kalkar.
- `UserOut.is_guest: bool`, `is_approved` kalkar; `email: str | None`.
- `RegisterRequest` = `{email, full_name, password}` (fazla alanlar yok sayılır).
- `users.list_users` yalnızca `email IS NOT NULL`; `update_user` rol `member→admin` ve kullanıcının ilanı veya cv_check'i varsa `ConflictError` (Global Constraints mesajı). Eski "İlanı olan İK uzmanının rolü değiştirilemez" kuralı bununla değişir.
- `/users/{id}/approve|reject` uçları ve servisleri kalkar; `PENDING_APPROVAL` mesajı kalkar.
- CLI `transfer-jobs` hedefi ve `seed-demo --owner`: aktif `member` hesabı (misafir değil).
- Migration: `recruiter`/`seeker` → `member` (UPDATE; downgrade'de `member` → `recruiter`, cv_check sahibi olanlar `seeker`), sütun değişiklikleri; `alembic/env.py` SQLite'ta FK'yi migration süresince kapatır ve sonunda `PRAGMA foreign_key_check` boş değilse hata verir.

- [ ] **Step 1: Failing tests** — `test_migrations.py`: dolu DB (b799d41 head'inde recruiter + ilanı + audit + seeker + cv_check) → upgrade head: roller `member`, `email`/`password_hash` korunur, ilan ve cv_check duruyor; downgrade → eski şema ve satırlar duruyor. `test_seeker_access.py` → member uçları: admin tümünde 403; member hem `/jobs` hem `/cv-checks`'e 200. `test_users.py`: approve/reject uçları 404 (rota yok) — ya da testleri kaldır; `member→admin` ilanlıyken 409; liste misafir içermez. `test_register.py`: `account_type` gönderilse de 201 + `member`.
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Full backend verification** (`ruff check`, `ruff format --check`, `mypy app`, `pytest -q`)
- [ ] **Step 5: Commit** — `feat(auth): roller tek kullanıcı rolünde birleştirildi ve admin onayı kaldırıldı`

---

### Task 2: Misafir oturumu, gizli bağlantı, hesaba dönüşüm (backend)

**Files:** `app/services/auth.py`, `app/api/auth.py`, `app/core/security.py`, `app/core/deps.py`, `app/schemas/auth.py`, testler (`tests/api/test_guest.py` yeni, `test_isolation.py`).

**Interfaces — Consumes:** Task 1 modeli. **Produces:**
- `POST /auth/guest` → 201 `{user: UserOut, access_key: str}` + 30 günlük cookie; oturum varsa 409; IP/saat 10 → 429 (`guest_rate_limiter`).
- `POST /auth/access-key` `{access_key}` → 200 `UserOut` + cookie; geçersiz → 401 ve `login_rate_limiter`'a başarısızlık.
- `POST /auth/access-key/rotate` (MemberUser, misafir) → 200 `{access_key}`; hesaplı → 409.
- `POST /auth/register`: misafir oturumunda aynı satıra email/full_name/password yazar, `access_key_hash=None`, 201 + 8 saatlik cookie; e-posta alınmışsa 409 (mevcut mesaj). Audit `user.claim` (misafir dönüşümü), payload `{}`.
- `create_access_token(user_id, ttl)`; misafir 30 gün; yenileme kuralı ve `last_seen_at` yazımı `get_current_user`'da (cookie yenileme için yanıt nesnesi gerekiyorsa küçük bir middleware ya da bağımlılıkla — builder seçer, davranış testle sabit).
- Audit: `user.guest_create` (payload `{}`), `user.access_key_rotate` (payload `{}`); düz anahtar hiçbir yerde.

- [ ] **Step 1: Failing tests** (`test_guest.py`): misafir aç → cookie + anahtar (43+ karakter), `UserOut.is_guest`; DB'de `access_key_hash == sha256(key)` ve düz anahtar DB'nin hiçbir sütununda yok; ikinci TestClient anahtarla giriş → aynı kullanıcı, ilk misafirin açtığı ilan görünür; rotate → eski anahtar 401, yeni 200; oturumluyken `/auth/guest` 409; 11. misafir aynı IP'den 429; register (misafir oturumunda) → aynı user id, ilan yerinde, eski anahtar 401, misafir değil; hesaplı rotate 409; `last_seen_at` güncellenir; misafir cookie `Max-Age` 30 gün, hesap 8 saat; audit payload'larında anahtar yok. `test_isolation.py`: yabancı kayıt sahibi misafir olduğunda da 404 (parametrize'a misafir sahip varyantı).
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Full backend verification**
- [ ] **Step 5: Commit** — `feat(auth): misafir çalışma alanı ve gizli bağlantıyla erişim eklendi`

---

### Task 3: IP kotası ve misafir saklama süresi (backend)

**Files:** `app/core/security.py` (ya da yeni sınıf), `app/api/jobs.py` (yükleme), `app/api/cv_checks.py`, yeni `app/services/retention.py`, `app/main.py`, `app/cli.py`, testler (`tests/unit/test_retention.py`, `test_upload.py`, `test_cv_checks.py`, `test_cli.py`).

**Interfaces — Produces:**
- IP sınırlayıcılar: `upload_ip_limiter` (24 saatte 200 dosya; istek dosya sayısı kadar sayar, aşacaksa tüm istek 429 ve hiçbir dosya yazılmaz), `cv_check_ip_limiter` (24 saatte 20). Mesaj Global Constraints'teki. Test fixture'ı her testte sıfırlar.
- `retention.purge_inactive_guests(db, storage, *, now: datetime) -> int`; 30 gün kuralı (`coalesce(last_seen_at, created_at)`); silme sırası: adaylar+başvurular+notlar+dosyalar → ilanlar → cv_check'ler+dosyaları → audit `actor_id` NULL → kullanıcı; her silinen için audit `user.purge` (`entity_id` = id, actor None). Dosyalar DB commit'inden sonra silinir.
- `main.py`: açılışta ve 6 saatte bir arka plan iş parçacığında temizlik (testlerde çalışmamalı ya da zararsız olmalı).
- CLI `purge-guests` → silinen sayıyı yazar, çıkış 0.

- [ ] **Step 1: Failing tests** — `test_retention.py`: 31 gün önce görülmüş misafir (ilan + aday + not + cv_check + dosyalar + audit) silinir, dosyalar diskte yok, audit satırları kalır `actor_id` NULL; 29 günlük misafir ve 90 günlük hesap kalır; dönen sayı doğru. IP: 201. dosya 429 ve diskte yeni dosya yok; 21. değerlendirme 429. CLI `purge-guests`.
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Full backend verification**
- [ ] **Step 5: Commit** — `feat(infra): IP başına kota ve hesapsız çalışma alanı saklama süresi eklendi`

---

### Task 4: Arayüz

**Files:** `src/types/user.ts`, `src/api/auth.ts`, `src/hooks/useAuth.ts`, `src/lib/constants.ts`, `src/router.tsx`, `src/components/Sidebar.tsx`, yeni `src/pages/HomePage.tsx`, yeni `src/pages/AccessLinkPage.tsx`, yeni `src/components/WorkspaceLinkPanel.tsx`, `src/pages/RegisterPage.tsx`, `src/pages/LoginPage.tsx`, `src/pages/UsersPage.tsx`, guard bileşenleri (`RequireAuth`, `RequireRecruiter`/`RequireSeeker` → `RequireMember`, `RequireAdmin`, `HomeRedirect`), testler.

**Interfaces — Consumes:** Task 1–3 API. **Produces:**
- `UserRole = "admin" | "member"`; `User.is_guest`, `email: string | null`; `startGuest(): Promise<{user, access_key}>`, `loginWithAccessKey(key)`, `rotateAccessKey()`; hooks `useStartGuest`, `useAccessKeyLogin`, `useRotateAccessKey`.
- Rotalar: `/` HomePage (herkese açık; iki giriş; oturum yoksa tıklamada önce `startGuest`), `/baglanti/:key` AccessLinkPage, `/login`, `/register` herkese açık; member rotaları oturumsuzken `/`'e; admin member rotalarında `/users`'a.
- `WorkspaceLinkPanel`: "Bağlantıyı kopyala" → rotate + `navigator.clipboard.writeText(`${origin}/baglanti/${key}`)` + "Kopyalandı" geri bildirimi; uyarı metni (Global Constraints); "Hesap aç" bağlantısı.
- Onay kuyruğu, onay rozeti, hesap türü radyoları ve ilgili testler kalkar; `ROLE_LABELS` admin "Admin", member "Kullanıcı".

- [ ] **Step 1: Failing tests** — HomePage: oturumsuz "Adayları değerlendir" tıklaması `POST /api/auth/guest` sonra `/jobs`; oturumluyken guest çağrısı yok. AccessLinkPage: geçerli → `/`; 401 → "Bağlantı geçersiz ya da yenilenmiş". Panel: kopyala → rotate isteği + clipboard çağrısı (mock) + "Kopyalandı"; uyarı metni görünür; hesaplı kullanıcıda panel yok. Guards: oturumsuz `/jobs` → `/`; admin `/cv-checks` → `/users`; member `/users` → `/`. Register: gövdede `account_type` yok; misafir oturumunda başlık "Hesap aç — çalışma alanın korunur". Login: "Hesapsız devam et" → `/`. Sidebar: member için "İlanlar" ve "CV Değerlendirmelerim" birlikte.
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4:** `npm run lint`, `format:check`, `typecheck`, `test`, `build`
- [ ] **Step 5: Commit** — `feat(ui): hesapsız kullanım, ana sayfa ve çalışma alanı bağlantısı eklendi`

---

### Task 5: Dokümanlar, tam doğrulama, elle deneme

- [ ] **Step 1:** Spec §6 doküman değişiklikleri (ISKELET 1.6, CLAUDE.md, README); spec durum satırı "uygulandı".
- [ ] **Step 2:** Tam doğrulama (backend 4 + frontend 5).
- [ ] **Step 3:** Geçici DB'de `LLM_PROVIDER=fake` ile spec §7'deki 8 adımlık API denemesi; yalnızca başlatılan süreci durdur, geçici dizini sil.
- [ ] **Step 4: Commit** — `docs: hesapsız kullanım dokümanlara işlendi`
