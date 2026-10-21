# KariyerAI — Hesapsız Kullanım: Kayıt Olmadan İki Taraf

> Durum: uygulandı (2026-10-21, `feat/hesapsiz-kullanim`). Kullanıcı "Geliştir" dedi (2026-10-20); §9'daki kararlar benim tahminlerim
> Önceki adım: [Çoklu işveren](2026-10-20-coklu-isveren-design.md) (`feat/coklu-isveren`). Bu iş o dalın üstüne kurulur ve onun admin onayı kısmını geri alır.
> Onaylanınca ISKELET.md (sürüm 1.6), CLAUDE.md ve README güncellenir.

## 1. Amaç ve neden

Kullanıcı (proje sahibi) uygulamaya **kayıt zorunluluğu olmasın** istiyor: "web sitesini açıp kayıt olmadan kullanabilsinler".

Kullanıcının kararları:
- **İki taraf da hesapsız kullanılır:** iş arayan (CV geliştirme) ve İK (aday değerlendirme).
- **Veri ertesi gün de durur:** İK uzmanının ilanları ve adayları kaybolmaz.
- **Başka bilgisayardan da ulaşılır.**
- **Hesap isteğe bağlıdır:** isteyen hesap açar, kimse zorlanmaz.
- **Admin onayı kalkar.**

## 2. Hedefler, hedef olmayanlar, kaçınılacaklar

**Hedefler**
- Siteyi açan kişi giriş ekranı görmeden ana sayfada iki girişle karşılaşır: "CV'mi geliştir" ve "Adayları değerlendir". İlk işlemde kendisine sessizce bir **misafir çalışma alanı** açılır.
- Misafir, **gizli çalışma alanı bağlantısıyla** başka cihazdan da aynı veriye ulaşır.
- Misafir istediğinde hesap açar; verisi hesabına geçer.

**Hedef olmayanlar**
- E-posta gönderimi (bağlantıyı e-postayla yollamak). Kullanıcı bağlantıyı kendisi kopyalar.
- Misafir çalışma alanını mevcut bir hesaba birleştirmek (giriş yapınca misafir verisi o hesaba taşınmaz).
- Çalışma alanını birden çok kişiyle paylaşma ve ekip yetkileri.

**Kaçınılacaklar**
- Bir misafirin başka bir misafirin ya da hesabın verisini görmesi. Çoklu işveren yalıtımı aynen geçerlidir.
- Gizli bağlantının loglara, denetim kaydına ya da hata mesajına düşmesi.
- Hesapsız kullanımın LLM kotasını sınırsız harcayabilmesi.
- Kullanılmayan misafir verisinin (başkalarının CV'leri) süresiz saklanması.

## 3. Kullanıcı akışı

1. **Ana sayfa (`/`):** Oturum olsun olmasın herkese açıktır. Kısa tanıtım, iki büyük giriş ("CV'mi geliştir" → `/cv-checks`, "Adayları değerlendir" → `/jobs`), köşede "Giriş yap" ve "Hesap aç".
2. **İlk işlem:** Oturumu olmayan kişi bir girişe tıklayınca istemci `POST /api/auth/guest` çağırır. Sunucu misafir kullanıcı açar, oturum cookie'si verir ve **bir kez** gizli erişim anahtarını döndürür; sonra kullanıcı hedef sayfaya gider.
3. **Bağlantı paneli:** Misafir oturumunda kenar çubuğunda "Çalışma alanı bağlantın" kutusu bulunur:
   - "Bağlantıyı kopyala": anahtarın kendisi yalnızca oluşturulduğu anda bilinir, bu yüzden düğme her basışta **yeni bağlantı oluşturur** (eskisi geçersiz olur) ve panoya kopyalar.
   - Uyarı: "Bu bağlantıyı bilen herkes çalışma alanına girer. Hesapsız çalışma alanları 30 gün kullanılmazsa silinir."
   - "Hesap aç" bağlantısı.
4. **Başka cihaz:** `/baglanti/<anahtar>` adresi `POST /api/auth/access-key` çağırır. Anahtar geçerliyse oturum açılır ve ana sayfaya gidilir. Geçersizse "Bağlantı geçersiz ya da yenilenmiş" mesajı ve ana sayfaya bağlantı gösterilir.
5. **Hesap açma:** `/register` yalnızca ad, e-posta ve şifre ister (hesap türü seçimi kalkar).
   - Misafir oturumundaysa misafir **hesaba dönüşür**: aynı kullanıcı satırına e-posta ve şifre yazılır, erişim anahtarı silinir, ilanlar ve değerlendirmeler yerinde kalır.
   - Oturumu yoksa yeni hesap açılır.
   - Her iki durumda da hemen giriş yapılır; onay beklenmez.
6. **Giriş (`/login`):** Bugünkü gibi e-posta ve şifreyle. Altında "Hesapsız devam et" bağlantısı ana sayfaya gider.
7. **Admin:** Yalnızca hesapları yönetir (bugünkü gibi `/users`, `/audit`). Onay kuyruğu kalkar. Misafirler kullanıcı listesinde görünmez.

## 4. Kararlar ve teknik yaklaşım

### 4.1 Roller

- `recruiter` ve `seeker` rolleri tek role birleşir: **`member`**. Rol enum'u `admin | member` olur; migration mevcut `recruiter`/`seeker` satırlarını `member` yapar.
- Her `member` (misafir ya da hesaplı) hem işveren uçlarını hem `/cv-checks` uçlarını kullanır. Sahiplik kuralları aynen sürer:
  - İşveren verisi `jobs.created_by` üzerinden süzülür.
  - Değerlendirmeler `cv_checks.owner_id` üzerinden süzülür.
  - Başkasının kaydı 404 döner.
- `RecruiterUser` ve `SeekerUser` yerine tek bağımlılık gelir: **`MemberUser`**. Admin, member uçlarında 403 alır.
- Admin'in `PATCH /users` ile rol değiştirmesi:
  - `member` → `admin`: kullanıcının ilanı ya da değerlendirmesi varsa 409 "Verisi olan kullanıcı yönetici yapılamaz; önce ilanları aktarın (transfer-jobs)". Bu, çoklu işverendeki kuralın genelleştirilmiş halidir.
  - `admin` → `member`: serbest.

### 4.2 Misafir kullanıcı (veri modeli)

Misafir, **ayrı tablo değil, `users` tablosunda bir satırdır.** Böylece tüm sahiplik ilişkileri (`jobs.created_by`, `cv_checks.owner_id`) değişmeden çalışır.

`users` tablosundaki değişiklikler:

| Sütun | Değişiklik |
|---|---|
| `email` | NULL olabilir (misafir). UNIQUE kalır; SQLite birden çok NULL'a izin verir. |
| `password_hash` | NULL olabilir (misafir). |
| `full_name` | Misafirde boş metin `""`. |
| `access_key_hash` | Yeni, `CHAR(64)` NULL, UNIQUE. Erişim anahtarının SHA-256'sı. |
| `last_seen_at` | Yeni, datetime NULL. |
| `is_approved` | Kaldırılır. |

- **Misafir tanımı:** `email IS NULL`. Pydantic `UserOut` alanı: `is_guest: bool`.
- **Erişim anahtarı:** `secrets.token_urlsafe(32)`. DB'de yalnızca SHA-256 özeti tutulur; düz anahtar yalnızca oluşturma yanıtında döner, hiçbir yerde saklanmaz ya da loglanmaz.
- **SQLite kısıtı:** Nullability değişikliği tabloyu yeniden kurmayı gerektirir; `foreign_keys=ON` iken bu, çoklu işverendeki migration hatasının aynısını verir.
  - Migration ortamı (`alembic/env.py`) SQLite'ta migration'dan önce `PRAGMA foreign_keys=OFF` uygular.
  - Migration'dan sonra `PRAGMA foreign_key_check` çalıştırır; boş değilse hata verir.
  - Dolu veritabanında upgrade/downgrade testi zorunludur (`tests/unit/test_migrations.py`'deki mevcut desen).

### 4.3 Uçlar

| Metot | Yol | Yetki | Açıklama |
|---|---|---|---|
| POST | `/auth/guest` | herkes | Misafir açar + cookie; yanıt `{user, access_key}`. IP başına saatte 10 → 429. Zaten oturum varsa 409 "Zaten bir oturumunuz var". |
| POST | `/auth/access-key` | herkes | `{access_key}` → geçerliyse misafir oturumu + `UserOut`; değilse 401 "Bağlantı geçersiz ya da yenilenmiş". Giriş hız sınırını (başarısız deneme) paylaşır. |
| POST | `/auth/access-key/rotate` | misafir | Yeni anahtar üretir, eskisini geçersiz kılar → `{access_key}`. Hesaplı kullanıcı 409. |
| POST | `/auth/register` | herkes | `{email, full_name, password}`; `account_type` kalkar (gönderilirse yok sayılır). Misafir oturumu varsa o satırı hesaba çevirir; yoksa yeni `member` açar. Her durumda 201 + cookie. |
| POST | `/auth/login` | herkes | Değişmez; misafir satırları (`email NULL`) e-postayla bulunamaz. |
| — | `/users/{id}/approve`, `/users/{id}/reject` | — | Kaldırılır. |
| GET | `/users` | admin | Yalnızca hesaplar (`email IS NOT NULL`). |

**Oturum süresi:**
- Misafir cookie'si 30 gün geçerlidir; her istekte, son yenilemeden 1 günden fazla geçmişse yeniden set edilir.
- Hesaplı kullanıcıda bugünkü 8 saat korunur.
- JWT süresi cookie süresiyle aynıdır.

**`last_seen_at`:** `get_current_user`'da güncellenir. Gereksiz yazmayı önlemek için son değerden 1 saatten fazla geçmişse yazılır.

### 4.4 Kota (hesap olmadığı için IP başına)

- **Mevcut kullanıcı başına sınırlar kalır:** 24 saatte 100 CV ve 10 değerlendirme.
- **Yeni IP başına bellek içi sınırlar:** `LoginRateLimiter` gibi kayan pencere; IP ne DB'ye ne loga yazılır.
  - Misafir açma: IP başına saatte 10.
  - CV yükleme: IP başına 24 saatte 200 dosya.
  - CV değerlendirme: IP başına 24 saatte 20.
  - Sınır aşılınca 429: "Bu ağdan bugün çok fazla istek geldi. Lütfen yarın tekrar deneyin."
- IP sınırları hesaplı kullanıcılar dahil herkese uygulanır. Bellek içi olduğu için süreç yeniden başlayınca sıfırlanır (giriş sayacıyla aynı kabul).

### 4.5 Saklama süresi

- `last_seen_at` (yoksa `created_at`) üzerinden **30 günden eski misafirler** silinir. Silinenler:
  - ilanları, adayları, başvuruları ve notları;
  - değerlendirmeleri;
  - diskteki tüm CV dosyaları;
  - kullanıcı satırı.
- Denetim kayıtlarındaki `actor_id` NULL yapılır (FK'nin yolunu açmak için). Kayıtlar kalır, yalnızca id ve durum içerdikleri için kişisel veri yoktur.
- Audit: `user.purge` kaydı yalnızca silinen misafir id'siyle yazılır (`actor_id` NULL).
- Hesaplı kullanıcıların verisi otomatik silinmez.
- Çalıştırma:
  - Uygulama açılışında arka plan iş parçacığında, sonra 6 saatte bir.
  - Elle: `uv run python -m app.cli purge-guests`. Silinen sayıyı yazar.
- Servis: `services/retention.py::purge_inactive_guests(db, storage, *, now) -> int`.

### 4.6 Arayüz

- **Herkese açık rotalar:** `/` (yeni `HomePage`), `/login`, `/register`, `/baglanti/:key`.
- **Member rotaları** (`/jobs*`, `/applications/*`, `/cv-checks*`): oturum yoksa `/`'e yönlenir (bugün `/login`'e gidiyordu).
- **Admin:** `/users`, `/audit`. Admin member rotalarına giderse `/users`'a yönlenir.
- **`homePathFor`:**
  - admin → `/users`
  - member → `/`; ana sayfa oturum açıkken de iki girişi gösterir.
- **Kenar çubuğu (member):**
  - Bağlantılar: "İlanlar", "CV Değerlendirmelerim".
  - Misafirse bağlantı paneli; hesaplıysa ad ve "Çıkış".
- **`RegisterPage`:**
  - Hesap türü seçimi kalkar.
  - Misafir oturumundaysa başlık "Hesap aç — çalışma alanın korunur" olur.
- **Kalkanlar:** `UsersPage` onay kuyruğu ve kenar çubuğu onay rozeti.
- **Rozetler ve uyarılar:**
  - `ROLE_LABELS`: admin "Admin", member "Kullanıcı".
  - "Bu puan bir öneridir; karar İK uzmanına aittir." ve iş arayan uyarısı aynen kalır.

## 5. Gizlilik ve güvenlik

- Gizli bağlantı bir paroladır: yalnızca özeti saklanır, loglanmaz, audit payload'ına girmez, URL'si sunucu loglarına düşmesin diye API'ye **gövdede** gönderilir. `/baglanti/:key` yalnızca istemci rotasıdır.
- Misafirin yüklediği CV'ler başkalarına aittir. Hesapsız kullanımda veri 30 gün kullanılmazsa silinir. Ana sayfada kısa bir not bulunur: "Yüklediğin CV'ler yalnızca senin çalışma alanında tutulur; 30 gün kullanılmayan hesapsız çalışma alanları silinir."
- Yalıtım testleri (`test_isolation.py`) misafirle de çalıştırılır: misafir A, misafir B'nin ve hesaplı kullanıcının kayıtlarına 404 alır.

## 6. Doküman değişiklikleri

- **ISKELET.md 1.6:**
  - §1 hedef kullanıcı: tek `member` rolü, misafir, isteğe bağlı hesap.
  - F1: giriş isteğe bağlı.
  - F13: kayıt sadeleşir, misafirden hesaba dönüşüm.
  - F16: admin onayı kaldırılır, yerine misafir çalışma alanı ve bağlantı gelir.
  - F17: yalıtım misafirleri de kapsar.
  - Yeni F18 (IP kotası), F19 (30 gün saklama).
  - §3.2 rotalar, §3.3 uçlar, §3.4 `users` sütunları, §5 güvenlik (tüm `/api` uçlarının oturum istemesi kuralı: herkese açık uçlar listelenir), V5.
- **CLAUDE.md:** proje açıklaması ve `purge-guests` komutu.
- **README:** "Hesapsız kullanım" bölümü.

## 7. Doğrulama

- Tam doğrulama hatasız. Yeni migration dolu veritabanında upgrade/downgrade testinden geçer.
- Geçici veritabanında `LLM_PROVIDER=fake` ile API düzeyinde uçtan uca deneme:
  1. Misafir aç.
  2. İlan aç, CV yükle.
  3. Bağlantıyla ikinci istemciden gir, aynı ilanı gör.
  4. Bağlantıyı yenile; eski bağlantı 401 dönsün.
  5. Hesaba dönüştür; ilan yerinde dursun.
  6. Ayrı bir misafir ilk ilana 404 alsın.
  7. Admin member uçlarında 403 alsın.
  8. `purge-guests` eski misafiri ve dosyalarını silsin.
- Yerel geliştirme veritabanında `alembic upgrade head` çalışsın; önce yedek alınır.

## 8. Builder'a bırakılanlar

- Bellek içi IP sınırlayıcının sınıf tasarımı (`LoginRateLimiter`'ı genelleştirmek ya da yanına koymak).
- Periyodik temizlik iş parçacığının yapısı (mevcut `_requeue_in_background` deseni).
- Ana sayfa yerleşimi (docs/TASARIM.md token'larıyla).

## 9. Benim kararlarım (kullanıcı "Geliştir" diyerek tahminlerimi kabul etti; ayrıca onaylamadı)

1. İş arayan / İK uzmanı rolleri tek `member` rolünde birleşiyor; herkes iki tarafı da kullanıyor.
2. Misafir ayrı tablo değil, e-postası boş bir kullanıcı satırı.
3. Başka cihazdan erişim gizli bağlantıyla. "Kopyala" her seferinde yeni bağlantı üretiyor ve eskisini geçersiz kılıyor, çünkü düz anahtar saklanmıyor.
4. Hesapsız çalışma alanları 30 gün kullanılmazsa siliniyor.
5. IP başına bellek içi sınırlar: saatte 10 misafir, günde 200 CV, günde 20 değerlendirme.
6. Misafir oturumu 30 gün, hesaplı oturum 8 saat.
7. Giriş yapınca misafir verisi o hesaba taşınmıyor; yalnızca misafir oturumundayken "Hesap aç" veriyi koruyor.
8. Admin onayı ve onay kuyruğu tamamen kalkıyor (`is_approved` sütunu siliniyor).
9. Veri sahibi bir kullanıcının admin yapılması 409 ile engelleniyor.
