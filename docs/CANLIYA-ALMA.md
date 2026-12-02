# KariyerAI'yi canlıya alma

Bu belge uygulamayı internetten erişilebilir hâle getirmeyi anlatır: başka bir kişi bir adres
açıp giriş yapabilir ve CV değerlendirebilir.

## Nasıl çalışır?

Repo kökündeki `Dockerfile` tek bir imaj üretir:

- Arayüz (`frontend/`) derlenir ve **API ile aynı adresten** sunulur. Oturum cookie'si aynı
  origin'de kalır, CORS gerekmez.
- Açılışta sırasıyla: veritabanı migration'ları (`alembic upgrade head`), ilk yönetici kurulumu
  (`python -m app.cli bootstrap-admin`), sunucu (`uvicorn`, tek worker).
- Veritabanı (SQLite) ve yüklenen CV'ler `/app/backend/data` klasöründe durur. Bu klasör **kalıcı
  bir diske** bağlanmalıdır; yoksa her yeniden dağıtımda tüm veriler silinir.
- `COOKIE_SECURE=true` varsayılandır: uygulama **HTTPS arkasında** çalışmalıdır (aşağıdaki
  barındırmaların hepsi HTTPS'i kendisi sağlar).

## Ortam değişkenleri

| Değişken | Zorunlu | Açıklama |
|---|---|---|
| `JWT_SECRET` | ✅ | En az 32 karakter, rastgele. Üretmek için: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. `.env.example`'daki örnek değerle uygulama başlamaz |
| `LLM_PROVIDER` | ✅ | `groq`, `gemini`, `gemini,groq` ya da (yalnızca deneme için) `fake` |
| `GROQ_API_KEY` / `GEMINI_API_KEY` | Sağlayıcıya göre | README "Yapay zekâ sağlayıcısı" bölümü |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | İlk açılışta | Hiç yönetici yoksa bu bilgilerle oluşturulur (şifre en az 10 karakter). Yönetici oluştuktan sonra `ADMIN_PASSWORD` silinebilir; sonraki açılışlarda yok sayılır |
| `COOKIE_SECURE` | — | İmajda `true`. Yalnızca HTTPS olmayan yerel denemede `false` yapın |
| `FORWARDED_ALLOW_IPS` | — | Giriş denemesi sınırı (dakikada 10) gerçek istemci IP'sine göre çalışsın diye `X-Forwarded-For` yalnızca özel ağdaki proxy'den kabul edilir. Barındırmanın proxy'si genel bir IP'den geliyorsa onun adresini ekleyin |
| `DEMO_MODE`, `DEMO_EMAIL`, `DEMO_PASSWORD` | Demo kurulumda | `DEMO_MODE=true` iken boş veritabanına demo ilanı yüklenir, İK uzmanı hesabı oluşturulur ve bilgileri giriş sayfasında gösterilir |
| `PORT` | — | Barındırma belirler; varsayılan 8000 |

`DATABASE_URL`, `UPLOAD_DIR` ve `FRONTEND_DIST_DIR` imajda ayarlıdır, değiştirmeyin.

## Seçenek 1: Render ücretsiz demo (önerilen, kart gerekmez)

Repo kökündeki `render.yaml` ücretsiz bir servis tanımlar. Bu bir **tanıtım (demo)
kurulumudur**, gerçek işe alım için değildir:

- Ücretsiz planda kalıcı disk yoktur. Servis 15 dakika trafik almazsa uyur; uyanınca (~1 dakika)
  **veritabanı ve yüklenen CV'ler sıfırlanır**.
- Bu yüzden `DEMO_MODE=true` ile her açılışta yönetici hesabı, paylaşılabilir demo hesabı ve 20
  sentetik adaylı demo ilanı yeniden kurulur. Ziyaretçi her zaman dolu bir uygulama görür.
- Ziyaretçilerin eklediği ilanlar, CV'ler ve kullanıcılar bir sonraki sıfırlamada silinir.

Adımlar:

1. (İsteğe bağlı ama önerilir) [console.groq.com](https://console.groq.com)'dan ücretsiz bir
   Groq API anahtarı alın (kart gerekmez). Anahtarsız da çalışır (`LLM_PROVIDER=fake`), ama o
   zaman yüklenen CV'ler gerçek yapay zekâ ile değil, deneme istemcisiyle değerlendirilir.
2. [render.com](https://render.com)'da GitHub hesabınızla oturum açın (kart istenmez).
3. **New → Blueprint** seçin, bu repoyu ve dağıtılacak dalı seçin.
4. Render şu değerleri sorar (`JWT_SECRET`'ı kendisi üretir):
   - `LLM_PROVIDER`: `groq` (anahtar aldıysanız) ya da `fake`
   - `GROQ_API_KEY`: Groq anahtarı (`fake` seçtiyseniz boş bırakın)
   - `ADMIN_EMAIL`, `ADMIN_PASSWORD`: yalnızca sizin kullanacağınız yönetici hesabı
   - `DEMO_EMAIL`, `DEMO_PASSWORD`: ziyaretçilerin kullanacağı İK uzmanı hesabı. Bu bilgiler
     **giriş sayfasında herkese açık gösterilir**; başka bir yerde kullandığınız şifreyi
     yazmayın (şifreler en az 10 karakter)
5. **Apply**'a basın. İlk derleme birkaç dakika sürer. Adres
   `https://kariyerai-xxxx.onrender.com` biçimindedir.
6. Adresi paylaşın; demo hesabı giriş sayfasında görünür ve "Bilgileri forma doldur" ile tek
   tıkla girilir. İlk açılışta servis uyuyorsa sayfanın
   gelmesi bir dakika kadar sürebilir.

> ⚠️ **Demo'da gerçek CV yüklenmemeli.** Veriler ücretsiz katmandaki yapay zekâ sağlayıcısına (ABD)
> gider ve diskte korunmaz. Ziyaretçilere yalnızca uydurma (sentetik) CV yüklemelerini söyleyin;
> `backend/tests/fixtures/` ve `backend/evals/cvs/` içindeki örnekler kullanılabilir.

Gerçek kullanım için veriyi kalıcı tutan bir kurulum gerekir: `render.yaml`'da `plan: starter`
yapıp bir `disk` ekleyin (ücretli) ya da Seçenek 2'yi kullanın.

## Seçenek 2: Docker çalıştırabilen herhangi bir sunucu

Fly.io, Railway, bir VPS vb. Aynı imaj kullanılır; tek koşul `/app/backend/data` için kalıcı disk
(volume) ve önünde HTTPS.

```bash
docker build -t kariyerai .
```

```bash
docker run -d --name kariyerai -p 8000:8000 -v kariyerai-data:/app/backend/data -e JWT_SECRET=<rastgele-48-karakter> -e LLM_PROVIDER=groq -e GROQ_API_KEY=<anahtar> -e ADMIN_EMAIL=admin@sirket.com -e ADMIN_PASSWORD=<en-az-10-karakter> kariyerai
```

Kendi sunucunuzda önüne HTTPS sağlayan bir ters proxy (Caddy, nginx) koyun. HTTPS olmadan
denemek için `-e COOKIE_SECURE=false` ekleyin; aksi halde tarayıcı oturum cookie'sini göndermez.

Sunucuda kabuk erişiminiz varsa yöneticiyi ortam değişkeni yerine gizli girişle de
oluşturabilirsiniz:

```bash
docker exec -it kariyerai python -m app.cli create-admin --email admin@sirket.com
```

## Canlıya almadan önce kontrol listesi

- [ ] **KVKK:** CV metinleri seçilen yapay zekâ sağlayıcısına (ABD) gönderilir. Şirketin hukuk
      birimi onayı ve aday aydınlatma metni gerekir
      ([KVKK-AYDINLATMA-TASLAGI.md](KVKK-AYDINLATMA-TASLAGI.md)). Gerçek CV'ler için Gemini'nin
      **ücretli** katmanını kullanın; Groq'ta Data Controls → Zero Data Retention açık olmalı.
- [ ] `JWT_SECRET` rastgele ve gizli; hiçbir yere commit edilmedi.
- [ ] `/app/backend/data` kalıcı diske bağlı (servisi yeniden başlatıp verinin durduğunu kontrol edin).
- [ ] Adres HTTPS ile açılıyor; giriş yapılabiliyor.
- [ ] Yönetici oluştuktan sonra `ADMIN_PASSWORD` barındırma ayarlarından silindi.
- [ ] Yedekleme: kalıcı diskteki `kariyerai.db` ve `uploads/` düzenli olarak yedekleniyor
      (barındırmanın disk anlık görüntüsü özelliği yeterlidir).

## Bilinen sınırlar

- Tek süreç, tek worker: giriş denemesi sayacı ve yapay zekâ eşzamanlılık sınırı bellek içindedir.
  Uygulamayı birden fazla kopya (instance) olarak ölçeklemeyin; ISKELET'teki 1–20 kullanıcı için
  tek kopya yeterlidir.
- SQLite tek diskte çalışır. Daha büyük kullanım için PostgreSQL'e geçiş (ISKELET §2.2) ayrı bir iştir.
