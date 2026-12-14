"""Karriereseiten im echten Browser öffnen (Chromium über Playwright).

Viele Firmen laden ihre Stellenliste erst per JavaScript nach (eingebettete Bewerbersysteme,
"Mehr laden"-Knöpfe, Seiten 1/2/3 …). Das sieht der einfache Abruf nicht. Hier wird jede
gefundene Karriereseite wie von einem Menschen geöffnet:
  * Cookie-Banner bestätigen
  * "Mehr laden"/"Weitere Stellen" so oft klicken, bis nichts mehr kommt, und nach unten scrollen
  * Seitennummern/"Weiter" durchblättern
  * alle eingebetteten Rahmen (iframes) mit auslesen
  * Links auf Bewerbersysteme oder weitere Karriereseiten eine Ebene tiefer verfolgen
"""
import asyncio
import os
import re
import time
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from .crawler import (ATS_RX, GENDER_RX, KARRIERE_RX, _abs, _gleiche_firma, _jsonld_jobs,
                      _link_jobs, _sauber)

COOKIE_RX = re.compile(r"^\s*(alle\s+)?(cookies\s+)?(akzeptieren|zulassen|annehmen|erlauben)|"
                       r"^\s*(accept|allow)(\s+all)?(\s+cookies)?\s*$|^\s*zustimmen|einverstanden|"
                       r"^\s*alle\s+(auswählen|bestätigen)|^\s*ok(ay)?\s*$|verstanden", re.I)
MEHR_RX = re.compile(r"(mehr|weitere)\s+(laden|anzeigen|stellen|jobs|ergebnisse|stellenangebote|einblenden)|"
                     r"load\s+more|show\s+more|more\s+jobs|alle\s+(stellen|jobs|stellenangebote)\s+anzeigen|"
                     r"^\s*mehr\s*$", re.I)
WEITER_RX = re.compile(r"^\s*(weiter|nächste( seite)?|next( page)?|vor|›|»|>)\s*$", re.I)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")


async def _klick(page_or_frame, rx, max_mal=1, warten=1200):
    n = 0
    for _ in range(max_mal):
        try:
            loc = page_or_frame.get_by_role("button", name=rx)
            if await loc.count() == 0:
                loc = page_or_frame.get_by_role("link", name=rx)
            if await loc.count() == 0:
                break
            ziel = None
            for i in range(min(await loc.count(), 5)):
                if await loc.nth(i).is_visible():
                    ziel = loc.nth(i)
                    break
            if ziel is None:
                break
            await ziel.click(timeout=2500)
            n += 1
            await page_or_frame.wait_for_timeout(warten)
        except Exception:
            break
    return n


async def _scrollen(page, mal=6):
    hoehe = 0
    for _ in range(mal):
        try:
            neu = await page.evaluate("document.body ? document.body.scrollHeight : 0")
            if neu == hoehe:
                break
            hoehe = neu
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(900)
        except Exception:
            break


def _auswerten(html, url):
    soup = BeautifulSoup(html, "lxml")
    jobs = _jsonld_jobs(soup, url) + _link_jobs(soup, url, True)
    weiter = []
    for a in soup.find_all("a", href=True):
        href = _abs(url, a["href"])
        if not href or re.search(r"\.(pdf|jpg|png|zip|docx?)$", href, re.I):
            continue
        text = _sauber(a.get_text(" "))
        if GENDER_RX.search(text):
            continue
        if ATS_RX.search(href) or KARRIERE_RX.search(href) or KARRIERE_RX.search(text):
            weiter.append(href)
    return jobs, weiter


async def _seite(context, url, dom, budget_ende):
    """Öffnet eine URL, holt alles heraus. Gibt (jobs, weitere_urls) zurück."""
    jobs, weiter = [], []
    page = await context.new_page()
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=25000)
        try:
            await page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass
        await _klick(page, COOKIE_RX, 1, 800)
        for fr in page.frames[1:]:
            await _klick(fr, COOKIE_RX, 1, 500)
        for runde in range(12):  # Seiten 1..n durchblättern
            if time.time() > budget_ende:
                break
            await _scrollen(page)
            await _klick(page, MEHR_RX, 25, 1500)
            for fr in page.frames[1:]:
                await _klick(fr, MEHR_RX, 25, 1500)
            for fr in page.frames:
                try:
                    html = await fr.content()
                except Exception:
                    continue
                j, w = _auswerten(html, fr.url or url)
                jobs += j
                weiter += w
            if await _klick(page, WEITER_RX, 1, 1800) == 0:
                break
    except Exception:
        pass
    finally:
        try:
            await page.close()
        except Exception:
            pass
    weiter = [w for w in dict.fromkeys(weiter)
              if ATS_RX.search(w) or _gleiche_firma(w, dom)]
    return jobs, weiter


async def _firma(browser, firma, sem, budget_ende, pro_firma=90):
    async with sem:
        if time.time() > budget_ende:
            return firma, [], 0
        ende = min(budget_ende, time.time() + pro_firma)
        context = await browser.new_context(user_agent=UA, locale="de-DE", ignore_https_errors=True,
                                            viewport={"width": 1366, "height": 2000})
        context.set_default_timeout(15000)
        # Bilder/Schriften/Videos nicht laden – schneller
        await context.route(re.compile(r"\.(png|jpe?g|gif|webp|svg|woff2?|ttf|mp4|webm)(\?|$)", re.I),
                            lambda r: r.abort())
        dom = firma.get("domain", "")
        offen = list(dict.fromkeys(firma.get("_k_urls") or []))[:4]
        besucht, jobs = set(), []
        try:
            while offen and len(besucht) < 7 and time.time() < ende:
                url = offen.pop(0)
                if url in besucht:
                    continue
                besucht.add(url)
                j, w = await _seite(context, url, dom, ende)
                jobs += j
                for x in w:
                    if x not in besucht and x not in offen and (ATS_RX.search(x) or KARRIERE_RX.search(x)):
                        offen.append(x)
        finally:
            await context.close()
        return firma, jobs, len(besucht)


async def _alle(firmen, parallel, max_minuten, log, ergebnisse):
    from playwright.async_api import async_playwright
    budget_ende = time.time() + max_minuten * 60
    async with async_playwright() as p:
        exe = os.environ.get("JOBRADAR_CHROMIUM") or None
        browser = await p.chromium.launch(executable_path=exe,
                                          args=["--no-sandbox", "--disable-dev-shm-usage"])
        sem = asyncio.Semaphore(parallel)

        async def sicher(f):
            # harte Grenze je Firma – eine hängende Seite darf nichts blockieren
            try:
                ergebnisse.append(await asyncio.wait_for(_firma(browser, f, sem, budget_ende), 150))
            except Exception:
                pass

        tasks = [asyncio.create_task(sicher(f)) for f in firmen]
        rest = max(5, budget_ende - time.time())
        await asyncio.wait(tasks, timeout=rest)
        for t in tasks:
            t.cancel()
        try:
            await asyncio.wait_for(browser.close(), 10)
        except Exception:
            pass


def _im_thread(ziel, max_minuten, log):
    """Startet die Browser-Arbeit in einem eigenen Thread und wartet höchstens max_minuten+2."""
    import threading
    th = threading.Thread(target=lambda: _sicher_run(ziel, log), daemon=True)
    th.start()
    th.join(max_minuten * 60 + 120)
    if th.is_alive():
        log("  Browser: Zeitgrenze erreicht – nehme bisherige Ergebnisse")


def _sicher_run(coro_fn, log):
    try:
        asyncio.run(coro_fn())
    except Exception as e:
        log(f"  Browser-Fehler: {e.__class__.__name__}: {str(e)[:150]}")


def rendere(firmen, parallel=6, max_minuten=25, log=print):
    """Öffnet die Karriereseiten der Firmen im Browser. Gibt Liste (firma, jobs, seiten) zurück."""
    if not firmen:
        return []
    log(f"3b) Öffne {len(firmen)} Karriereseiten im Browser ({parallel} parallel, max. {max_minuten} min) …")
    ergebnisse = []
    _im_thread(lambda: _alle(firmen, parallel, max_minuten, log, ergebnisse), max_minuten, log)
    return list(ergebnisse)


async def _text(browser, url, sem):
    async with sem:
        context = await browser.new_context(user_agent=UA, locale="de-DE", ignore_https_errors=True)
        await context.route(re.compile(r"\.(png|jpe?g|gif|webp|svg|woff2?|ttf|mp4|webm)(\?|$)", re.I),
                            lambda r: r.abort())
        page = await context.new_page()
        text = ""
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            try:
                await page.wait_for_load_state("networkidle", timeout=8000)
            except Exception:
                pass
            await _klick(page, COOKIE_RX, 1, 600)
            teile = []
            for fr in page.frames:
                try:
                    teile.append(await fr.evaluate(
                        "() => { const m = document.querySelector('main, article, [role=main]') || document.body;"
                        " return m ? m.innerText : ''; }"))
                except Exception:
                    pass
            text = re.sub(r"\s+", " ", " ".join(teile)).strip()[:8000]
        except Exception:
            pass
        finally:
            await context.close()
        return url, text


async def _texte(urls, parallel, max_minuten, out):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        exe = os.environ.get("JOBRADAR_CHROMIUM") or None
        browser = await p.chromium.launch(executable_path=exe, args=["--no-sandbox", "--disable-dev-shm-usage"])
        sem = asyncio.Semaphore(parallel)

        async def sicher(u):
            try:
                url, txt = await asyncio.wait_for(_text(browser, u, sem), 120)
                out[url] = txt
            except Exception:
                pass

        tasks = [asyncio.create_task(sicher(u)) for u in urls]
        await asyncio.wait(tasks, timeout=max_minuten * 60)
        for t in tasks:
            t.cancel()
        try:
            await asyncio.wait_for(browser.close(), 10)
        except Exception:
            pass


def texte(urls, parallel=8, max_minuten=15, log=print):
    """Liest den sichtbaren Text von Anzeigen-Seiten im Browser. Gibt {url: text} zurück."""
    urls = list(dict.fromkeys(u for u in urls if u and u.startswith("http")))
    if not urls:
        return {}
    log(f"  Öffne {len(urls)} Anzeigen im Browser, deren Text sonst nicht lesbar ist …")
    out = {}
    _im_thread(lambda: _texte(urls, parallel, max_minuten, out), max_minuten, log)
    return dict(out)
