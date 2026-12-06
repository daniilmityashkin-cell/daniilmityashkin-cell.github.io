#!/usr/bin/env python3
"""Сборка сайта DANIL66 из одного файла с работами.

Все работы лежат в works.json. Этот скрипт по нему:
  * обновляет карусели Reels / Видео / Лендинг на главной (index.html);
  * собирает страницы /reels/, /video/, /design/;
  * собирает страницу политики /privacy/ (данные оператора берутся из tools/site.json);
  * собирает прайс и окна услуг на главной из services.json;
  * собирает sitemap.xml.

Ссылки на файлы получают метку версии из содержимого файла (?v=...), поэтому
после замены видео браузеры сами подтянут новую версию.

Запуск:
  python3 tools/build.py          пересобрать сайт
  python3 tools/build.py --check  только проверить, что всё собрано и файлы на месте
                                  (так запускает GitHub при каждом изменении)
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://portfolio-danil.ru"
TG = "https://t.me/noirout"
IG = "https://instagram.com/prostoout"

SECTIONS = {
    "reels": dict(num="01", title="Reels", sub="ВЕРТИКАЛЬНЫЕ РОЛИКИ", grid="v",
                  desc="Все Reels и вертикальные ролики DANIL66: коммерческие эдиты, fashion-съёмка, speed ramp, субтитры."),
    "video": dict(num="02", title="Видео", sub="ГОРИЗОНТАЛЬНЫЕ РОЛИКИ", grid="h",
                  desc="Все горизонтальные видео DANIL66: кинематографичная съёмка, репортажи с мероприятий, промо, эдиты."),
    "design": dict(num="03", title="Лендинг", sub="САЙТЫ И ВОРОНКИ ЗАЯВОК", grid="d",
                   desc="Лендинги DANIL66: сайт под услугу, воронка заявок в Telegram."),
}

errors = []
WORKS, SERVICES = {}, {}

def ver(url):
    """url with a content hash, so a replaced file is never served from cache"""
    f = ROOT / url.lstrip("/")
    if not f.is_file():
        errors.append(f"нет файла: {url}")
        return url
    return f"{url}?v={hashlib.md5(f.read_bytes()).hexdigest()[:8]}"

def esc(s):
    return html.escape(s, quote=True)

def plural(n):
    if n % 10 == 1 and n % 100 != 11:
        return "работа"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "работы"
    return "работ"

# ---------- shared page parts ----------
def head(title, desc, path, css_ver):
    return f'''<!doctype html>
<html lang="ru">
<head>
  <title>Данил — монтаж Reels и Shorts от 1 300₽</title>
  <meta name="description" content="Портфолио, примеры работ и условия сотрудничества">
  <meta property="og:type" content="website">
  <meta property="og:url" content="https://portfolio-danil.ru/">
  <meta property="og:title" content="Данил — монтаж Reels и Shorts от 1 300₽">
  <meta property="og:description" content="Портфолио, примеры работ и условия сотрудничества">
  <meta property="og:image" content="https://portfolio-danil.ru/og-preview-v2.jpg?v=2">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="Данил — монтаж Reels и Shorts от 1 300₽">
  <meta name="twitter:description" content="Портфолио, примеры работ и условия сотрудничества">
  <meta name="twitter:image" content="https://portfolio-danil.ru/og-preview-v2.jpg?v=2">
  <link rel="icon" type="image/png" href="https://portfolio-danil.ru/favicon-v2.png?v=2">
  <link rel="apple-touch-icon" href="https://portfolio-danil.ru/favicon-v2.png?v=2">
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, minimum-scale=1, viewport-fit=cover">

  <link rel="canonical" href="{SITE}{path}">

  <meta name="theme-color" content="#050505">

  <link rel="preload" href="/fonts/unbounded-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="{css_ver}">
  <script>document.documentElement.classList.add('js')</script>
  <script src="{ver('/consent.js')}" defer></script>
</head>'''

def footer():
    return f'''<footer>
  <img draggable="false" src="/brand/66-white.svg" alt="" width="60" height="57">
  <span>© DANIL66. Все права защищены</span>
  <p class="legal">Все работы, логотип и тексты сайта защищены авторским правом. Копирование и использование без письменного разрешения автора запрещено.<br>
  <a href="/privacy/">Политика обработки персональных данных</a></p>
  <p class="legal small">* Instagram и Threads принадлежат компании Meta Platforms Inc., деятельность которой признана экстремистской и запрещена на территории Российской Федерации.</p>
  <a href="#top" onclick="scrollTo(0,0);return false">Наверх ↑</a>
</footer>'''

GUARD = ("<script>/* no \"save image\" menu or dragging for the logo and works */"
         "document.addEventListener('contextmenu',e=>{if(e.target.closest('img,video,.logo,.card,.wcard'))e.preventDefault()});"
         "document.addEventListener('dragstart',e=>{if(e.target.closest('img,video'))e.preventDefault()});</script>")

def topbar(active):
    pills = "".join(f'<a class="pill{" on" if k == active else ""}" href="/{k}/">{v["title"]}</a>'
                    for k, v in SECTIONS.items())
    return f'''<header class="topbar">
  <a class="back" href="/" aria-label="На главную"><img draggable="false" src="/brand/66-white.svg" alt="DANIL66" width="40" height="38"><span>← Главная</span></a>
  <nav class="pills" aria-label="Разделы">{pills}<a class="pill" href="/#about">Обо мне</a><a class="pill" href="/#prices">Прайс</a></nav>
</header>'''

# ---------- cards ----------
def home_card(w):
    t = esc(w["title"])
    if "video" in w:
        return (f'      <figure class="card" data-cap="{t}"><video src="{ver(w["video"])}" poster="{ver(w["poster"])}" '
                f'muted loop playsinline preload="none"></video><span class="snd" aria-hidden="true">♪</span></figure>')
    size = img_size(w["image"]) or (4, 3)
    return (f'      <figure class="card" data-cap="{t}" style="--r:{size[0] / size[1]:.4f}"><img src="{ver(w["image"])}" '
            f'alt="{t}" loading="lazy"></figure>')

def grid_card(w, i):
    t = esc(w["title"])
    if "video" in w:
        media = (f'<video src="{ver(w["video"])}" poster="{ver(w["poster"])}" muted loop playsinline preload="none"></video>'
                 f'<span class="snd" aria-hidden="true">♪</span>')
        kind = "video"
        box = ""
    else:
        media = f'<img src="{ver(w["image"])}" alt="{t}" loading="lazy">'
        kind = "image"
        size = img_size(w["image"]) or (4, 3)
        box = f' style="--r:{size[0] / size[1]:.4f}"'
    return (f'      <figure class="wcard" data-kind="{kind}" data-reveal style="--d:{(i % 4) * 90}ms">'
            f'<div class="wbox"{box}>{media}</div><figcaption>{t}</figcaption></figure>')

def section_page(sid, works, css):
    c = SECTIONS[sid]
    title = f'{c["title"]} — все работы · DANIL66'
    cards = "\n".join(grid_card(w, i) for i, w in enumerate(works))
    n = len(works)
    return f'''{head(title, c["desc"], f"/{sid}/", css)}
<body class="page">
<div class="cursor-light" aria-hidden="true"></div>
{topbar(sid)}
<main>
  <section class="sec" data-amb id="works">
    <div class="sec-head" data-reveal><span class="num">{c["num"]}</span><h1 class="streak" data-t="{c["title"]}">{c["title"]}</h1><span class="outline">{c["sub"]}</span></div>
    <p class="count" data-reveal>{n} {plural(n)} · нажми, чтобы открыть</p>
    <div class="wrap">
      <div class="wgrid {c["grid"]}">
{cards}
      </div>
    </div>
    <div class="links" data-reveal><a href="/">← На главную</a><a href="/#prices">Прайс →</a><a href="{TG}" target="_blank" rel="noopener">Заказать →</a></div>
  </section>
</main>
{footer()}
<div class="modal" id="modal" hidden><button class="x" aria-label="Закрыть">×</button><div class="box"></div></div>
<script src="{ver('/works.js')}"></script>
{GUARD}
</body>
</html>
'''

def privacy_page(site, css):
    name = site.get("operator_name", "").strip()
    email = site.get("operator_email", "").strip()
    if not name or not email:
        errors.append("в tools/site.json не заполнены operator_name и operator_email (нужны для политики)")
    name = esc(name or "[ФИО НЕ УКАЗАНО]")
    email = esc(email or "[EMAIL НЕ УКАЗАН]")
    date = esc(site.get("policy_date", ""))
    title = "Политика обработки персональных данных · DANIL66"
    desc = "Политика обработки персональных данных сайта portfolio-danil.ru."
    return f'''{head(title, desc, "/privacy/", css)}
<body class="page">
{topbar("")}
<main>
  <section class="sec doc" id="privacy">
    <div class="wrap">
      <h1>Политика обработки персональных данных</h1>
      <p class="muted">Редакция от {date}</p>

      <h2>1. Общие положения</h2>
      <p>Настоящая политика составлена в соответствии с Федеральным законом от 27.07.2006 № 152-ФЗ «О персональных данных» и определяет порядок обработки персональных данных посетителей сайта <b>portfolio-danil.ru</b> (далее — Сайт).</p>
      <p>Оператор персональных данных: <b>{name}</b> (далее — Оператор). Связь с Оператором: <a href="mailto:{email}">{email}</a>, Telegram <a href="{TG}" target="_blank" rel="noopener">@noirout</a>.</p>

      <h2>2. Какие данные обрабатываются</h2>
      <p>Сайт не содержит форм и не запрашивает имя, телефон или адрес почты. Обрабатываются только технические данные, которые собирает сервис веб-аналитики «Яндекс Метрика» и только после согласия посетителя: файлы cookie, IP-адрес, сведения о браузере, устройстве и операционной системе, источник перехода, время посещения, действия на страницах (просмотры, клики, прокрутка, в том числе запись сеансов «Вебвизор»).</p>
      <p>Если посетитель сам пишет Оператору в Telegram или на почту, Оператор получает данные, которые посетитель указал в сообщении, и использует их только для ответа и обсуждения заказа.</p>

      <h2>3. Цели обработки</h2>
      <p>Анализ посещаемости и удобства Сайта, улучшение его работы; ответ на обращения и обсуждение заказов.</p>

      <h2>4. Правовое основание</h2>
      <p>Согласие посетителя, которое он даёт кнопкой «Принять» в уведомлении о cookie. Без согласия «Яндекс Метрика» на Сайте не загружается. Обращение в Telegram или на почту — согласие на обработку указанных в нём данных для ответа.</p>

      <h2>5. Передача данных третьим лицам</h2>
      <p>Данные веб-аналитики обрабатываются ООО «Яндекс» (сервис «Яндекс Метрика») по поручению Оператора, данные хранятся на серверах на территории Российской Федерации. Иным третьим лицам данные не передаются и не продаются.</p>

      <h2>6. Срок хранения</h2>
      <p>Данные аналитики хранятся в течение срока, установленного сервисом «Яндекс Метрика». Переписка хранится до достижения цели обращения или до отзыва согласия.</p>

      <h2>7. Права посетителя</h2>
      <p>Посетитель вправе получить сведения об обработке своих данных, потребовать их уточнения или удаления, отозвать согласие. Отозвать согласие на cookie можно в любой момент: <a href="#" data-cookie-reset>сбросить выбор</a> или удалить cookie в настройках браузера. Запросы направляются на <a href="mailto:{email}">{email}</a>, ответ — в течение 10 рабочих дней.</p>

      <h2>8. Защита данных</h2>
      <p>Оператор принимает необходимые правовые, организационные и технические меры для защиты персональных данных от неправомерного доступа, изменения, распространения и уничтожения.</p>

      <h2>9. Изменение политики</h2>
      <p>Оператор может изменять политику. Актуальная редакция всегда доступна на этой странице.</p>
    </div>
  </section>
</main>
{footer()}
{GUARD}
</body>
</html>
'''

def sitemap():
    urls = ["/", "/reels/", "/video/", "/design/", "/privacy/"]
    body = "\n".join(f"  <url><loc>{SITE}{u}</loc></url>" for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n'

def img_size(url):
    """(width, height) of a local JPEG/PNG without extra libraries"""
    f = ROOT / url.lstrip("/")
    try:
        data = f.read_bytes()
    except OSError:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    i = 2
    while i < len(data) - 9:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + int.from_bytes(data[i + 2:i + 4], "big")
    return None

def svc_media(works, ref):
    """preview tile keeping the work's own shape (vertical 9:16, horizontal 16:9, design by its size): nothing is cropped"""
    sid, title = ref
    w = next((x for x in works.get(sid, []) if x["title"] == title), None)
    if not w:
        errors.append(f"services.json: в works.json нет работы «{title}» в разделе {sid}")
        return ""
    if "video" in w:
        ratio = 9 / 16 if sid == "reels" else 16 / 9
        size = img_size(w["poster"])
        if size and sid != "reels":
            ratio = size[0] / size[1]
        return (f'<div class="svc-m{" vert" if ratio < 1 else ""}" style="--r:{ratio:.4f}"><video src="{ver(w["video"])}" poster="{ver(w["poster"])}" '
                f'muted loop playsinline preload="none"></video></div>')
    size = img_size(w["image"]) or (4, 3)
    return (f'<div class="svc-m img" style="--r:{size[0] / size[1]:.4f}"><img src="{ver(w["image"])}" alt="{esc(title)}" '
            f'loading="lazy"></div>')

def price_html(services):
    cards, modals = [], []
    for i, (key, s) in enumerate(services.items()):
        price = esc(s["price"])
        if s.get("from"):
            price = f'<small>от</small>{price}'
        if s.get("unit"):
            price += f' <small>/&nbsp;{esc(s["unit"])}</small>'
        cards.append(f'        <div class="price" data-reveal style="--d:{i * 90}ms"><h4>{esc(s["title"])}</h4><div class="p">{price}</div>'
                     f'<p>{esc(s["short"])}</p><button type="button" class="more" data-svc="{key}">Подробнее →</button></div>')
        details = ""
        if s.get("includes"):
            inc = "".join(f'<div class="svc-i"><b>{esc(a)}</b><p>{esc(b)}</p></div>' for a, b in s["includes"])
            details = f'''
      <div class="svc-sep"></div>
      <span class="svc-tag">Что входит в стоимость</span>
      <div class="svc-grid">{inc}</div>'''
        media = "".join(svc_media(WORKS, r) for r in s.get("media", []))
        row = " row" if s.get("media") and all(r[0] == "reels" for r in s["media"]) else ""  # all vertical: keep them in one line
        preview = f'\n      <div class="svc-media{row}">{media}</div>' if media else ""
        modals.append(f'''  <div class="svc" id="svc-{key}" role="dialog" aria-modal="true" aria-label="{esc(s["title"])}" hidden>
    <div class="svc-card">
      <button type="button" class="svc-x" aria-label="Закрыть">×</button>{preview}
      <h3>{esc(s["title"])}</h3>
      <div class="svc-price">{price}</div>
      <p class="svc-lead">{esc(s["lead"])}</p>{details}
      <a class="btn" href="{TG}" target="_blank" rel="noopener">Обсудить в Telegram →</a>
    </div>
  </div>''')
    return "\n".join(cards), "\n".join(modals)

def update_home(home, works):
    for sid in SECTIONS:
        m = re.search(r'(<section class="sec" data-amb id="%s">.*?<div class="stage">\n)(.*?)(\n      </div>)' % sid, home, re.S)
        if not m:
            errors.append(f"на главной не найдена карусель #{sid}")
            continue
        cards = "\n".join(home_card(w) for w in works[sid])
        home = home[:m.start(2)] + cards + home[m.end(2):]
    cards, modals = price_html(SERVICES)
    m = re.search(r'(<div class="prices">\n)(.*?)(\n      </div>)', home, re.S)
    if m:
        home = home[:m.start(2)] + cards + home[m.end(2):]
    else:
        errors.append("на главной не найден блок прайса")
    m = re.search(r'<!-- services -->.*?<!-- /services -->', home, re.S)
    block = "<!-- services -->\n" + modals + "\n<!-- /services -->"
    home = home[:m.start()] + block + home[m.end():] if m else home.replace("<footer", block + "\n\n<footer", 1)
    home = re.sub(r'<script src="/consent\.js[^"]*" defer></script>',
                  f'<script src="{ver("/consent.js")}" defer></script>', home)
    home = re.sub(r'<link rel="stylesheet" href="[^"]*style\.css[^"]*">',
                  f'<link rel="stylesheet" href="{ver("/style.css")}">', home)
    home = re.sub(r'<script src="[^"]*app\.js[^"]*"></script>', f'<script src="{ver("/app.js")}"></script>', home)
    return home

def main():
    check = "--check" in sys.argv
    global WORKS, SERVICES
    works = json.loads((ROOT / "works.json").read_text(encoding="utf-8"))
    WORKS = works
    SERVICES = json.loads((ROOT / "services.json").read_text(encoding="utf-8"))
    site = json.loads((ROOT / "tools/site.json").read_text(encoding="utf-8"))
    for sid in SECTIONS:
        if not works.get(sid):
            errors.append(f"в works.json нет раздела {sid}")
        for w in works.get(sid, []):
            if not w.get("title") or not ("video" in w or "image" in w):
                errors.append(f"{sid}: у работы нет названия или файла: {w}")
            if "video" in w and "poster" not in w:
                errors.append(f"{sid}: у видео «{w.get('title')}» нет обложки (poster)")

    css = ver("/style.css")
    out = {
        "index.html": update_home((ROOT / "index.html").read_text(encoding="utf-8"), works),
        "privacy/index.html": privacy_page(site, css),
        "sitemap.xml": sitemap(),
    }
    for sid in SECTIONS:
        out[f"{sid}/index.html"] = section_page(sid, works.get(sid, []), css)

    stale = []
    for rel, text in out.items():
        f = ROOT / rel
        old = f.read_text(encoding="utf-8") if f.exists() else None
        if old != text:
            stale.append(rel)
            if not check:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text, encoding="utf-8")

    if check and stale:
        errors.append("сайт не пересобран после изменения works.json (запусти python3 tools/build.py): " + ", ".join(stale))
    for e in errors:
        print("ОШИБКА:", e)
    if not check:
        print("Пересобрано:", ", ".join(stale) if stale else "ничего не изменилось")
    sys.exit(1 if errors else 0)

if __name__ == "__main__":
    main()
