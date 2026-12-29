# نصب Fly IT Center روی سرور لینوکس (کنار سایت‌های دیگر)

Fly IT Center روی یک زیردامنهٔ جدا (مثلاً `it.example.com`) کنار سایتی که از قبل روی سرور هست اجرا می‌شود و به آن سایت دست زده نمی‌شود. دو روش هست؛ اول ببینید پورت 80 و 443 دست کیست:

```bash
sudo ss -ltnp | grep -E ':(80|443) '
```

- اگر `docker-proxy` دیده می‌شود و جلوی سایت فعلی یک کانتینر Caddy است: **روش Docker + Caddy** (پایین).
- اگر `nginx` دیده می‌شود: **روش nginx** (بخش دوم همین راهنما).
- اگر چیز دیگری است، هیچ‌کدام را اجرا نکنید.

---

# روش Docker + Caddy

Fly IT Center در یک کانتینر جدا اجرا می‌شود که به شبکهٔ Docker همان Caddy وصل است و هیچ پورتی روی اینترنت باز نمی‌کند. یک بلوک به Caddyfile اضافه می‌شود و Caddy بدون ری‌استارت تنظیم را می‌خواند، پس سایت فعلی قطع نمی‌شود. گواهی HTTPS را خود Caddy می‌گیرد.

مثال‌ها برای پروژهٔ financeFly در `/root/FinanceFly` و زیردامنهٔ `it.flydigital.ir` نوشته شده‌اند.

**پیش‌نیاز:** رکورد A زیردامنه به IP سرور، با سرویس ابری (CDN) خاموش.

## ۱. انتقال و استخراج

از کامپیوتر خودتان:

```bash
scp Fly-IT-Center-2.6.0-Server.zip root@finance.flydigital.ir:~
```

روی سرور:

```bash
apt install -y unzip
```

```bash
cd ~ && unzip -o Fly-IT-Center-2.6.0-Server.zip && cd Fly-IT-Center
```

## ۲. نام شبکهٔ Docker

```bash
docker network ls | grep financefly
```

باید `financefly_default` دیده شود. اگر نام دیگری بود، در دستور بعد قبل از `docker compose` بنویسید `PROXY_NETWORK=نام_شبکه`.

## ۳. ساخت و اجرای کانتینر

```bash
docker compose -f deploy/docker/compose.yml up -d --build
```

بعد از یکی دو دقیقه باید `healthy` نشان دهد:

```bash
docker compose -p flyit ps
```

## ۴. اضافه‌کردن زیردامنه به Caddy

اول یک نسخهٔ پشتیبان از Caddyfile:

```bash
cd /root/FinanceFly && cp Caddyfile Caddyfile.before-flyit
```

بلوک جدید را به انتهای فایل اضافه کنید. اگر زیردامنهٔ شما `it.flydigital.ir` نیست، قبلش آن را در فایل `~/Fly-IT-Center/deploy/docker/Caddyfile.snippet` عوض کنید:

```bash
cat ~/Fly-IT-Center/deploy/docker/Caddyfile.snippet >> Caddyfile
```

> Caddyfile به‌صورت یک فایل تکی داخل کانتینر وصل شده است. فقط با `cat ... >>` یا `cat ... >` تغییرش دهید؛ بعضی ویرایشگرها فایل را جایگزین می‌کنند و کانتینر تغییر را نمی‌بیند.

بررسی درستی تنظیم (باید `Valid configuration` بنویسد):

```bash
docker compose -f docker-compose.yml -f compose.prod.yml exec caddy caddy validate --config /etc/caddy/Caddyfile
```

اعمال بدون ری‌استارت:

```bash
docker compose -f docker-compose.yml -f compose.prod.yml exec caddy caddy reload --config /etc/caddy/Caddyfile
```

اگر validate خطا داد، فایل قبلی را برگردانید (سایت فعلی تا وقتی reload نکنید دست نخورده است):

```bash
cat Caddyfile.before-flyit > Caddyfile
```

## ۵. ورود اول

`https://it.flydigital.ir` را باز کنید. کلید راه‌اندازی:

```bash
docker compose -p flyit exec flyit cat /data/bootstrap.txt
```

## به‌روزرسانی

از داخل برنامه بک‌آپ بگیرید، فایل Server جدید را مثل مرحلهٔ ۱ استخراج کنید و دوباره بزنید:

```bash
cd ~/Fly-IT-Center && docker compose -f deploy/docker/compose.yml up -d --build
```

داده‌ها در volume جدای `flyit_flyit-data` می‌مانند. Caddyfile دوباره لازم نیست.

## عیب‌یابی

| مشکل | دستور |
|---|---|
| وضعیت | `docker compose -p flyit ps` |
| خطاهای برنامه | `docker compose -p flyit logs --tail 50` |
| خطاهای Caddy و گواهی | `docker logs financefly-caddy-1 --tail 50` |

اگر هنگام ساخت، نصب بسته‌های پایتون به PyPI وصل نشد، آدرس mirror سرویس‌دهنده را بدهید:

```bash
docker compose -f deploy/docker/compose.yml build --build-arg PIP_INDEX_URL=https://MIRROR/simple
```

---

# روش nginx

این روش برای سروری است که سایت فعلی پشت nginx نصب‌شده روی خود سرور است. برنامه فقط روی `127.0.0.1` گوش می‌دهد و nginx آن را با HTTPS نشان می‌دهد. در دستورها به‌جای `it.example.com` زیردامنهٔ واقعی خودتان را بنویسید.

## پیش‌نیاز

- سرور Ubuntu 22.04 به بالا یا Debian 12 به بالا (پایتون ۳.۱۰ یا جدیدتر).
- nginx که سایت فعلی پشت آن است (در خروجی `ss` بالا).

- رکورد DNS از نوع A برای زیردامنه که به IP سرور اشاره کند. **سرویس ابری (CDN) آن را خاموش نگه دارید** تا گرفتن گواهی HTTPS کار کند.

## ۱. نصب بسته‌های لازم

```bash
sudo apt update
```

```bash
sudo apt install -y python3-venv unzip curl certbot python3-certbot-nginx
```

## ۲. انتقال فایل به سرور

فایل `Fly-IT-Center-2.6.0-Server.zip` را از کامپیوتر خودتان به سرور بفرستید (به‌جای `user@SERVER` نام کاربری و IP سرور را بنویسید):

```bash
scp Fly-IT-Center-2.6.0-Server.zip user@SERVER:~
```

روی سرور:

```bash
unzip -o Fly-IT-Center-2.6.0-Server.zip && cd Fly-IT-Center
```

## ۳. نصب

```bash
sudo bash deploy/install.sh it.example.com
```

این اسکریپت:

- برنامه را در `/opt/fly-it-center` و داده‌ها را در `/var/lib/fly-it` می‌گذارد،
- کاربر سیستمی `flyit` می‌سازد تا برنامه با دسترسی root اجرا نشود،
- سرویس `fly-it` را می‌سازد که با روشن‌شدن سرور خودکار بالا می‌آید،
- یک فایل nginx جدا فقط برای این زیردامنه اضافه می‌کند. اگر تنظیم nginx خطا داشته باشد، فایل را برمی‌دارد و nginx را ری‌لود نمی‌کند، پس سایت‌های دیگر آسیبی نمی‌بینند.

برنامه به‌طور پیش‌فرض روی پورت داخلی 8701 اجرا می‌شود. اگر این پورت گرفته باشد، اسکریپت خطا می‌دهد؛ پورت دیگری بدهید:

```bash
sudo bash deploy/install.sh it.example.com 8702
```

در پایان، **کلید راه‌اندازی اولیه** چاپ می‌شود. آن را نگه دارید.

## ۴. گرفتن گواهی HTTPS

```bash
sudo certbot --nginx -d it.example.com
```

certbot گواهی را می‌گیرد، خطوط HTTPS را به فایل nginx همین زیردامنه اضافه می‌کند و تمدید را خودکار می‌کند.

## ۵. ورود اول

`https://it.example.com` را باز کنید، کلید راه‌اندازی را وارد کنید و حساب مدیر اصلی را بسازید.

اگر کلید را گم کردید:

```bash
sudo cat /var/lib/fly-it/bootstrap.txt
```

## به‌روزرسانی

۱. از داخل برنامه یک بک‌آپ بگیرید.
۲. فایل Server نسخهٔ جدید را مثل مرحلهٔ ۲ منتقل و استخراج کنید.
۳. همان دستور نصب را دوباره بزنید. داده‌ها و تنظیم HTTPS دست نمی‌خورند.

## عیب‌یابی

| مشکل | دستور |
|---|---|
| وضعیت سرویس | `sudo systemctl status fly-it` |
| خطاهای برنامه | `sudo journalctl -u fly-it -n 50` |
| راه‌اندازی دوباره | `sudo systemctl restart fly-it` |
| خطای nginx | `sudo nginx -t` |

اگر نصب بسته‌های پایتون به PyPI وصل نمی‌شود، آدرس mirror که سرویس‌دهنده‌تان می‌دهد را این‌طور به اسکریپت بدهید:

```bash
sudo PIP_INDEX_URL=https://MIRROR/simple bash deploy/install.sh it.example.com
```

---

# نکته‌ها برای هر دو روش

## امنیت

این برنامه رمزها و اطلاعات زیرساخت را نگه می‌دارد. اگر روی اینترنت باز باشد، هر کسی صفحهٔ ورود را می‌بیند. بهتر است دسترسی را فقط به IP دفتر محدود کنید.

**در روش Docker + Caddy:** در Caddyfile، در بلوک زیردامنه، علامت `#` را از جلوی دو خط `@outside` و `respond` بردارید، IP دفتر را بنویسید و مثل مرحلهٔ ۴ با `cat` اعمال، validate و reload کنید.

**در روش nginx:**

در فایل `/etc/nginx/sites-available/fly-it.conf` علامت `#` را از جلوی خطوط `allow` و `deny all` بردارید، IP خودتان را بنویسید و بعد:

```bash
sudo nginx -t && sudo systemctl reload nginx
```

## محدودیت مهم: دسترسی به شبکهٔ داخلی

دریافت اطلاعات از سوئیچ Cisco (SSH) و همگام‌سازی ESXi از **خود سرور** انجام می‌شود. اگر سرور در دیتاسنتر است و به IPهای داخلی شرکت (مثل `192.168.x.x`) دسترسی ندارد، این دو امکان کار نمی‌کنند؛ بقیهٔ برنامه کار می‌کند. برای این دو، سرور باید از طریق VPN به شبکهٔ داخلی وصل باشد، یا این بخش را روی نسخهٔ ویندوزی داخل شبکه انجام دهید.
