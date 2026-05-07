from playwright.sync_api import sync_playwright
import json
import re
from urllib.parse import urlparse


URL = ""


# ─────────────────────────────────────────────
# Utils
# ─────────────────────────────────────────────

def clean(text):
    return re.sub(r"\s+", " ", text).strip() if text else None


# ─────────────────────────────────────────────
# Coordenadas (FIX REAL)
# ─────────────────────────────────────────────

def extract_coordinates(page):
    """
    Fotocasa actual: coordenadas vienen en link de Google Maps
    """
    try:
        link = page.locator("a[href*='google.com/maps']").first
        href = link.get_attribute("href")

        if not href:
            return None

        # Formato: /@lat,lng,zoom
        if "/@" in href:
            part = href.split("/@")[1]
            coords = part.split(",")

            return {
                "lat": float(coords[0]),
                "lng": float(coords[1])
            }

    except:
        pass

    return None


# ─────────────────────────────────────────────
# Features (3 hab, 2 baños, etc.)
# ─────────────────────────────────────────────

def extract_features(page):
    result = {}

    items = page.locator("ul.re-DetailHeader-features li")
    count = items.count()

    for i in range(count):
        txt = clean(items.nth(i).inner_text())

        if not txt:
            continue

        if "hab" in txt:
            result["habitaciones"] = txt
        elif "baño" in txt:
            result["banos"] = txt
        elif "m²" in txt:
            result["metros"] = txt
        elif "Planta" in txt:
            result["planta"] = txt

    return result


# ─────────────────────────────────────────────
# Extras (sui-SectionInfo)
# ─────────────────────────────────────────────

def extract_section_info(page):
    extras = []

    sections = page.locator("section.sui-SectionInfo")
    count = sections.count()

    for i in range(count):
        section = sections.nth(i)

        items = section.locator("li")
        for j in range(items.count()):
            txt = clean(items.nth(j).inner_text())
            if txt:
                extras.append(txt)

    return extras


# ─────────────────────────────────────────────
# Básico
# ─────────────────────────────────────────────

def extract_basic(page):
    data = {}

    try:
        data["titulo"] = clean(page.locator("h1").first.inner_text())
    except:
        data["titulo"] = None

    try:
        data["precio"] = clean(page.locator(".re-DetailHeader-price").first.inner_text())
    except:
        data["precio"] = None

    try:
        data["municipio"] = clean(page.locator(".re-DetailHeader-municipalityTitle").first.inner_text())
    except:
        data["municipio"] = None

    try:
        data["descripcion"] = clean(page.locator(".re-DetailDescription").first.inner_text())
    except:
        data["descripcion"] = None

    return data


# ─────────────────────────────────────────────
# Scroll inteligente (IMPORTANTE)
# ─────────────────────────────────────────────

def auto_scroll(page):
    """
    Fotocasa carga contenido bajo demanda.
    Este scroll fuerza render de secciones ocultas.
    """
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(1500)

    # scroll progresivo (mejor que salto directo)
    for i in range(3):
        page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {(i+1)/3})")
        page.wait_for_timeout(1200)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        print(f"\n🏠 Scrapeando: {URL}\n")

        page.goto(URL, wait_until="domcontentloaded")

        # 🔥 scroll necesario
        auto_scroll(page)

        result = {"url": URL}

        # ── básico
        result.update(extract_basic(page))

        # ── características
        result.update(extract_features(page))

        # ── extras
        result["extras"] = extract_section_info(page)

        # ── coordenadas (FIX FINAL)
        result["coordenadas"] = extract_coordinates(page)

        browser.close()

        print("\n=================== RESULTADO ====================")
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()