"""
Scraper de Idealista con Selenium + perfil real de Chrome
=========================================================
Usa tu propio perfil de Chrome (con cookies y sesión real)
para evitar el bloqueo de Idealista.

IMPORTANTE: Cierra Chrome completamente antes de ejecutar.

Uso:
    pip install selenium
    python idealista_scraper.py --url https://www.idealista.com/inmueble/111339331/
"""

import json
import time
import argparse
import re
import sys
import os
import shutil
from dataclasses import dataclass, asdict, field
from urllib.parse import urlparse, parse_qs, unquote
from typing import Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


# ─── Modelo de datos ────────────────────────────────────────────────────────

@dataclass
class Anuncio:
    url: Optional[str] = None
    titulo: Optional[str] = None
    precio: Optional[str] = None
    habitaciones: Optional[str] = None
    banos: Optional[str] = None
    metros: Optional[str] = None
    planta: Optional[str] = None
    barrio: Optional[str] = None
    descripcion: Optional[str] = None
    extras: list = field(default_factory=list)
    precio_m2: Optional[str] = None
    certificado_energetico: Optional[str] = None
    referencia: Optional[str] = None
    ubicacion: Optional[str] = None


# ─── Configuración ──────────────────────────────────────────────────────────

def detectar_chrome():
    """Devuelve la ruta al binario de Chrome según el sistema operativo."""
    if sys.platform == "win32":
        candidatos = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
    elif sys.platform == "darwin":
        candidatos = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ]
    else:  # Linux
        candidatos = [
            "/usr/bin/google-chrome",
            "/usr/bin/google-chrome-stable",
            "/usr/bin/chromium-browser",
            "/usr/bin/chromium",
            shutil.which("google-chrome") or "",
            shutil.which("chromium-browser") or "",
            shutil.which("chromium") or "",
        ]
    return next((r for r in candidatos if r and os.path.isfile(r)), None)


def detectar_perfil_chrome():
    """Devuelve la ruta al perfil de usuario de Chrome según el SO."""
    if sys.platform == "win32":
        return os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\User Data")
    elif sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Google/Chrome")
    else:  # Linux
        return os.path.expanduser("~/.config/google-chrome")


def crear_driver(headless=False):
    opts = Options()

    chrome_path = detectar_chrome()
    if chrome_path:
        opts.binary_location = chrome_path
        print(f"🔍 Chrome encontrado en: {chrome_path}")
    else:
        print("⚠️  Chrome no encontrado en rutas habituales, Selenium intentará detectarlo...")

    # Evitar detección
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1400,900")
    opts.add_argument("--lang=es-ES")
    # User-agent real (sin "HeadlessChrome" que delata el modo headless)
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )

    if headless:
        opts.add_argument("--headless=new")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--disable-software-rasterizer")
        opts.add_argument("--disable-extensions")
        print("\U0001f576\ufe0f  Modo headless activado (stealth)")

    # Selenium Manager descarga chromedriver automáticamente
    driver = webdriver.Chrome(options=opts)

    # Quitar flags que delatan automatización
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3]});
            Object.defineProperty(navigator, 'languages', {get: () => ['es-ES', 'es']});
            window.chrome = { runtime: {} };
        """
    })

    return driver


# ─── Parser ─────────────────────────────────────────────────────────────────

def parsear_anuncio(driver, url) -> Anuncio:
    anuncio = Anuncio(url=url)

    # ── Título ────────────────────────────────────────────────────────
    try:
        anuncio.titulo = driver.find_element(By.TAG_NAME, "h1").text.strip()
    except:
        pass

    # ── Precio ────────────────────────────────────────────────────────
    try:
        numero = driver.find_element(By.CSS_SELECTOR, ".info-data-price .txt-bold").text.strip()
        anuncio.precio = f"{numero} €"
    except:
        # Fallbacks si cambia la estructura
        for selector in [".info-data-price", ".price-row"]:
            try:
                el = driver.find_element(By.CSS_SELECTOR, selector)
                txt = " ".join(el.text.strip().split())  # Normalizar espacios/saltos
                if txt:
                    anuncio.precio = txt
                    break
            except:
                continue

    # ── Precio por m² ─────────────────────────────────────────────────
    try:
        els = driver.find_elements(By.CSS_SELECTOR, ".flex-feature-details")
        for i, el in enumerate(els):
            if "Precio por m²" in el.text and i + 1 < len(els):
                anuncio.precio_m2 = els[i + 1].text.strip()
                break
    except:
        pass

    # ── Características básicas (.details-property-feature-one li) ────
    try:
        items = driver.find_elements(By.CSS_SELECTOR, ".details-property-feature-one li")
        for item in items:
            txt = item.text.strip()
            if not txt:
                continue
            if "m²" in txt and not anuncio.metros:
                anuncio.metros = txt
            elif "habitacion" in txt.lower() and not anuncio.habitaciones:
                anuncio.habitaciones = txt
            elif "baño" in txt.lower() and not anuncio.banos:
                anuncio.banos = txt
            elif "lanta" in txt.lower() and not anuncio.planta:
                anuncio.planta = txt
            else:
                anuncio.extras.append(txt)
    except:
        pass

    # ── Equipamiento (.details-property-feature-two li) ───────────────
    try:
        items = driver.find_elements(By.CSS_SELECTOR, ".details-property-feature-two li")
        for item in items:
            txt = item.text.strip()
            if txt and txt not in anuncio.extras:
                anuncio.extras.append(txt)
    except:
        pass

    # ── Ubicación (#headerMap) ────────────────────────────────────────
    try:
        items = driver.find_elements(By.CSS_SELECTOR, "#headerMap .header-map-list")
        partes = [i.text.strip() for i in items if i.text.strip()]
        anuncio.barrio = ", ".join(partes)
    except:
        pass

    # ── Descripción ───────────────────────────────────────────────────
    for selector in [".comment", "#description", ".adCommentsLanguage"]:
        try:
            el = driver.find_element(By.CSS_SELECTOR, selector)
            txt = el.text.strip()
            if len(txt) > 50:
                anuncio.descripcion = txt
                break
        except:
            continue

    # ── Certificado energético ────────────────────────────────────────
    try:
        el = driver.find_element(By.CSS_SELECTOR, "[class*='icon-energy']")
        cls = el.get_attribute("class")
        m = re.search(r'icon-energy-[a-g]-([a-gA-G])', cls)
        if m:
            anuncio.certificado_energetico = m.group(1).upper()
    except:
        pass

    # ── Ubicación ─────────────────────────────────────────────────────
    try:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)
        print("🔍 Buscando imagen del mapa para extraer ubicación...")

        img_element = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "sMap"))
        )
        img_src = img_element.get_attribute("src")
        if img_src:
            query = urlparse(img_src).query
            center = parse_qs(query)["center"][0]
            anuncio.ubicacion = unquote(center)        
             
    except Exception as e:
        print(f"❌ Error al extraer ubicación: {e}")
        pass

    # ── Referencia ────────────────────────────────────────────────────
    m = re.search(r'/inmueble/(\d+)/', url)
    if m:
        anuncio.referencia = m.group(1)

    return anuncio


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Scraper de Idealista")
    parser.add_argument("--url",     required=True, help="URL del anuncio")
    parser.add_argument("--output",  default="idealista_anuncio.json")
    parser.add_argument("--headless", action="store_true", help="Sin ventana (más probable que falle)")
    args = parser.parse_args()

    print(f"\n🏠 Scrapeando: {args.url}")
    print("⚠️  Cierra Chrome completamente antes de ejecutar\n")

    driver = crear_driver(headless=args.headless)

    try:
        driver.get(args.url)

        # Esperar a que cargue el título o el precio
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.TAG_NAME, "h1"))
            )
        except:
            print("⚠️  Timeout esperando h1 — parseando igualmente...")

        # Pausa humana
        time.sleep(3)

        # Comprobar si hay captcha
        if "captcha" in driver.current_url.lower() or "robot" in driver.page_source.lower():
            print("🤖 Captcha detectado — resuélvelo manualmente en el navegador y pulsa ENTER aquí...")
            time.sleep(5)

        anuncio = parsear_anuncio(driver, args.url)

        # Guardar JSON
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(asdict(anuncio), f, ensure_ascii=False, indent=2)

        print(f"\n✅ Anuncio scrapeado:")
        print(f"   📌 {anuncio.titulo}")
        print(f"   💶 {anuncio.precio or 'N/A'}  (📊 {anuncio.precio_m2 or 'N/A'})")
        print(f"   🛏  {anuncio.habitaciones or 'N/A'}  |  🚿 {anuncio.banos or 'N/A'}  |  📐 {anuncio.metros or 'N/A'}  |  🏢 {anuncio.planta or 'N/A'}")
        print(f"   📍 {anuncio.barrio or 'N/A'}")
        print(f"   🔧 {', '.join(anuncio.extras) if anuncio.extras else 'N/A'}")
        print(f"   🌿 Cert. energético: {anuncio.certificado_energetico or 'N/A'}")
        print(f"   📄 Ref: {anuncio.referencia or 'N/A'}")
        print(f"   📍 Ubicación {anuncio.ubicacion or 'N/A'}")
        print(f"\n💾 Guardado en '{args.output}'")

    finally:
        driver.quit()


if __name__ == "__main__":
    main()