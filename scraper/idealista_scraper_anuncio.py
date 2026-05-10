"""
Scraper de Idealista — un solo anuncio
=======================================
Scrape un anuncio concreto de Idealista dado su URL.

Uso local:
    DISPLAY=:99 python idealista_scraper.py --url https://www.idealista.com/inmueble/111339331/

Uso en Docker:
    docker run --shm-size=2gb \
        -v /tmp/chromium-docker:/root/.config/chromium \
        idealista-scraper --url "https://www.idealista.com/inmueble/111339331/"
"""

import json
import time
import argparse
import re
import sys
import os
import shutil
import random
from dataclasses import dataclass, asdict, field
from urllib.parse import urlparse, parse_qs, unquote
from typing import Optional

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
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


# ─── Utilidades ─────────────────────────────────────────────────────────────

def detectar_chrome():
    if sys.platform == "win32":
        candidatos = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
    elif sys.platform == "darwin":
        candidatos = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    else:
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


def espera_humana(minimo: float = 1.5, maximo: float = 6.0):
    """Pausa con distribución beta — más natural que uniform."""
    duracion = random.betavariate(2, 5) * (maximo - minimo) + minimo
    time.sleep(duracion)


def simular_scroll(driver, pasos: int = None):
    """Scroll gradual simulando lectura humana."""
    pasos = pasos or random.randint(3, 7)
    for _ in range(pasos):
        driver.execute_script(f"window.scrollBy(0, {random.randint(200, 500)})")
        time.sleep(random.uniform(0.4, 1.4))
    if random.random() < 0.4:
        driver.execute_script(f"window.scrollBy(0, -{random.randint(100, 300)})")
        time.sleep(random.uniform(0.3, 0.8))


def _hay_captcha(driver) -> bool:
    """Detecta captcha real buscando elementos visibles en el DOM."""
    if "captcha" in driver.current_url.lower():
        return True
    for sel in ["#datadome-captcha", ".captcha__human",
                "iframe[src*='captcha']", "iframe[src*='recaptcha']",
                "#recaptcha", ".g-recaptcha"]:
        try:
            els = driver.find_elements(By.CSS_SELECTOR, sel)
            if els and any(e.is_displayed() for e in els):
                return True
        except Exception:
            continue
    return False


# ─── Driver ─────────────────────────────────────────────────────────────────

def crear_driver() -> webdriver.Chrome:
    opts = Options()

    chrome_path = detectar_chrome()
    if chrome_path:
        opts.binary_location = chrome_path
        print(f"🔍 Chrome: {chrome_path}")

    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1440,900")
    opts.add_argument("--lang=es-ES,es;q=0.9")
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )

    # Perfil real con cookies (montado en Docker o local)
    for profile_path in [
        "/root/.config/chromium",           # Docker
        os.path.expanduser("~/.config/chromium"),   # Linux local
        os.path.expanduser("~/.config/google-chrome"),
    ]:
        if os.path.isdir(profile_path):
            opts.add_argument(f"--user-data-dir={profile_path}")
            opts.add_argument("--profile-directory=Default")
            print(f"👤 Perfil: {profile_path}")
            break
    else:
        print("⚠️  Sin perfil — usando sesión limpia")

    driver = webdriver.Chrome(options=opts)

    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', {
                get: () => {
                    const arr = [
                        { name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer' },
                        { name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai' },
                        { name: 'Native Client', filename: 'internal-nacl-plugin' }
                    ];
                    arr.__proto__ = PluginArray.prototype;
                    return arr;
                }
            });
            Object.defineProperty(navigator, 'languages', {
                get: () => ['es-ES', 'es', 'en-US', 'en']
            });
            window.chrome = {
                runtime: { connect: () => {}, sendMessage: () => {} },
                loadTimes: () => ({}),
                csi: () => ({})
            };
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) =>
                parameters.name === 'notifications'
                    ? Promise.resolve({ state: Notification.permission })
                    : originalQuery(parameters);
        """
    })

    return driver


# ─── Parser ─────────────────────────────────────────────────────────────────

def parsear_anuncio(driver, url: str) -> Anuncio:
    driver.get(url)
    anuncio = Anuncio(url=url)

    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "h1"))
        )
    except Exception:
        print("⚠️  Timeout esperando h1 — parseando igualmente...")

    print(f"📄 Página: {driver.title}")

    # Comportamiento humano
    espera_humana(1.5, 4.0)
    simular_scroll(driver)
    espera_humana(0.5, 1.5)

    if _hay_captcha(driver):
        print("🤖 Captcha detectado — esperando 30s para resolución manual...")
        time.sleep(5)

    # ── Título ────────────────────────────────────────────────────────
    try:
        anuncio.titulo = driver.find_element(By.TAG_NAME, "h1").text.strip()
    except Exception:
        pass

    # ── Precio ────────────────────────────────────────────────────────
    try:
        numero = driver.find_element(By.CSS_SELECTOR, ".info-data-price .txt-bold").text.strip()
        anuncio.precio = f"{numero} €"
    except Exception:
        for selector in [".info-data-price", ".price-row"]:
            try:
                el = driver.find_element(By.CSS_SELECTOR, selector)
                txt = " ".join(el.text.strip().split())
                if txt:
                    anuncio.precio = txt
                    break
            except Exception:
                continue

    # ── Precio por m² ─────────────────────────────────────────────────
    try:
        els = driver.find_elements(By.CSS_SELECTOR, ".flex-feature-details")
        for i, el in enumerate(els):
            if "Precio por m²" in el.text and i + 1 < len(els):
                anuncio.precio_m2 = els[i + 1].text.strip()
                break
    except Exception:
        pass

    # ── Características básicas ────────────────────────────────────────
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
    except Exception:
        pass

    # ── Equipamiento ──────────────────────────────────────────────────
    try:
        items = driver.find_elements(By.CSS_SELECTOR, ".details-property-feature-two li")
        for item in items:
            txt = item.text.strip()
            if txt and txt not in anuncio.extras:
                anuncio.extras.append(txt)
    except Exception:
        pass

    # ── Barrio ────────────────────────────────────────────────────────
    try:
        items = driver.find_elements(By.CSS_SELECTOR, "#headerMap .header-map-list")
        partes = [i.text.strip() for i in items if i.text.strip()]
        anuncio.barrio = ", ".join(partes)
    except Exception:
        pass

    # ── Descripción ───────────────────────────────────────────────────
    for selector in [".comment", "#description", ".adCommentsLanguage"]:
        try:
            el = driver.find_element(By.CSS_SELECTOR, selector)
            txt = el.text.strip()
            if len(txt) > 50:
                anuncio.descripcion = txt
                break
        except Exception:
            continue

    # ── Certificado energético ────────────────────────────────────────
    try:
        el = driver.find_element(By.CSS_SELECTOR, "[class*='icon-energy']")
        cls = el.get_attribute("class")
        m = re.search(r'icon-energy-[a-g]-([a-gA-G])', cls)
        if m:
            anuncio.certificado_energetico = m.group(1).upper()
    except Exception:
        pass

    # ── Referencia ────────────────────────────────────────────────────
    m = re.search(r'/inmueble/(\d+)/', url)
    if m:
        anuncio.referencia = m.group(1)

    # ── Coordenadas (imagen del mapa) ─────────────────────────────────
    try:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        espera_humana(1.5, 3.0)
        print("🔍 Buscando mapa...")

        # Intentar por ID primero, luego por src que contenga coordenadas
        img_src = None
        try:
            img_el = WebDriverWait(driver, 8).until(
                EC.presence_of_element_located((By.ID, "sMap"))
            )
            img_src = img_el.get_attribute("src")
        except Exception:
            pass

        # Fallback: buscar cualquier img con 'map' en la src
        if not img_src:
            for img in driver.find_elements(By.TAG_NAME, "img"):
                src = img.get_attribute("src") or ""
                if "map" in src.lower() and ("center" in src or "lat" in src):
                    img_src = src
                    break

        if img_src:
            query = urlparse(img_src).query
            params = parse_qs(query)
            if "center" in params:
                anuncio.ubicacion = unquote(params["center"][0])
            else:
                m_lat = re.search(r'lat[=:]([+-]?\d+\.\d+)', img_src)
                m_lng = re.search(r'lng[=:]([+-]?\d+\.\d+)', img_src)
                if m_lat and m_lng:
                    anuncio.ubicacion = f"{m_lat.group(1)},{m_lng.group(1)}"

        if anuncio.ubicacion:
            print(f"📍 Coordenadas: {anuncio.ubicacion}")
        else:
            print("⚠️  No se encontraron coordenadas")

    except Exception as e:
        print(f"❌ Error al extraer ubicación: {e}")

    return anuncio


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Scraper de un anuncio de Idealista")
    parser.add_argument("--url",    required=True, help="URL del anuncio")
    parser.add_argument("--output", default="idealista_anuncio.json")
    args = parser.parse_args()

    print(f"\n🏠 Scrapeando: {args.url}\n")

    driver = crear_driver()

    try:
        anuncio = parsear_anuncio(driver, args.url)

        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(asdict(anuncio), f, ensure_ascii=False, indent=2)

        print(f"\n✅ Resultado:")
        print(f"   📌 {anuncio.titulo or 'N/A'}")
        print(f"   💶 {anuncio.precio or 'N/A'}  (📊 {anuncio.precio_m2 or 'N/A'})")
        print(f"   🛏  {anuncio.habitaciones or 'N/A'}  |  🚿 {anuncio.banos or 'N/A'}  |  📐 {anuncio.metros or 'N/A'}  |  🏢 {anuncio.planta or 'N/A'}")
        print(f"   📍 {anuncio.barrio or 'N/A'}")
        print(f"   🗺️  Coords: {anuncio.ubicacion or 'N/A'}")
        print(f"   🔧 {', '.join(anuncio.extras) if anuncio.extras else 'N/A'}")
        print(f"   🌿 Cert. energético: {anuncio.certificado_energetico or 'N/A'}")
        print(f"   📄 Ref: {anuncio.referencia or 'N/A'}")
        print(f"\n💾 Guardado en '{args.output}'")

    finally:
        driver.quit()


if __name__ == "__main__":
    main()