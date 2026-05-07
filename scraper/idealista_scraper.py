"""
Scraper de Idealista con undetected-chromedriver + perfil real de Chrome
=========================================================================
Usa undetected-chromedriver + tu perfil real de Chrome para evitar
la detección anti-bot de Idealista (DataDome, etc.)

REQUISITOS:
    pip install undetected-chromedriver selenium pyautogui

IMPORTANTE: Cierra Chrome completamente antes de ejecutar.

Uso:
    python idealista_scraper.py --url https://www.idealista.com/venta-viviendas/valencia-valencia/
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
from typing import Optional
from urllib.parse import urlparse, parse_qs, unquote

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False
    print("⚠️  pyautogui no disponible — se omitirá el movimiento de ratón")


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
    if sys.platform == "win32":
        return os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\User Data")
    elif sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Google/Chrome")
    else:  # Linux — probar Chrome y Chromium
        for path in [
            os.path.expanduser("~/.config/google-chrome"),
            os.path.expanduser("~/.config/chromium"),  # ← añadir esto
        ]:
            if os.path.isdir(path):
                return path
        return os.path.expanduser("~/.config/chromium")  # fallback


def espera_humana(minimo: float = 1.5, maximo: float = 6.0):
    """
    Pausa con distribución beta: más probable estar cerca del mínimo,
    con cola larga hacia el máximo (como un humano real).
    """
    duracion = random.betavariate(2, 5) * (maximo - minimo) + minimo
    time.sleep(duracion)


def simular_scroll(driver, pasos: int = None):
    """Scroll gradual hacia abajo simulando lectura humana."""
    pasos = pasos or random.randint(3, 7)
    altura_total = driver.execute_script("return document.body.scrollHeight")
    for _ in range(pasos):
        paso = random.randint(200, 500)
        driver.execute_script(f"window.scrollBy(0, {paso})")
        time.sleep(random.uniform(0.4, 1.4))
    # A veces el humano sube un poco
    if random.random() < 0.4:
        driver.execute_script(f"window.scrollBy(0, -{random.randint(100, 300)})")
        time.sleep(random.uniform(0.3, 0.8))


def mover_raton_aleatorio():
    """Mueve el ratón a una posición aleatoria si pyautogui está disponible."""
    if not PYAUTOGUI_AVAILABLE:
        return
    try:
        pyautogui.moveTo(
            random.randint(300, 1100),
            random.randint(150, 700),
            duration=random.uniform(0.3, 1.2),
        )
    except Exception:
        pass  # En servidores sin pantalla esto puede fallar, lo ignoramos


# ─── Driver ─────────────────────────────────────────────────────────────────

def crear_driver(usar_perfil: bool = True) -> uc.Chrome:
    """
    Crea un driver de Chrome sin detección.
    - usa undetected-chromedriver (parchea los flags de automatización)
    - carga el perfil real del usuario (cookies, historial, extensiones)
    """
    opts = uc.ChromeOptions()

    chrome_path = detectar_chrome()
    if chrome_path:
        opts.binary_location = chrome_path
        print(f"🔍 Chrome: {chrome_path}")

    opts.add_argument("--lang=es-ES,es;q=0.9")
    opts.add_argument("--window-size=1440,900")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    # Timezone coherente con idioma español
    opts.add_argument("--tz=Europe/Madrid")

    if usar_perfil:
        profile_path = detectar_perfil_chrome()
        if os.path.isdir(profile_path):
            opts.add_argument(f"--user-data-dir={profile_path}")
            opts.add_argument("--profile-directory=Default")
            print(f"👤 Perfil Chrome: {profile_path}")
        else:
            print(f"⚠️  Perfil no encontrado en {profile_path} — usando perfil limpio")

    driver = uc.Chrome(options=opts, version_main=147)

    # Ocultar más señales de automatización
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
            // Borrar rastros de webdriver
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });

            // Simular plugins reales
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

            // Idiomas coherentes
            Object.defineProperty(navigator, 'languages', {
                get: () => ['es-ES', 'es', 'en-US', 'en']
            });

            // Chrome runtime presente
            window.chrome = {
                runtime: {
                    connect: () => {},
                    sendMessage: () => {},
                },
                loadTimes: () => ({}),
                csi: () => ({})
            };

            // Permisos normales
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) =>
                parameters.name === 'notifications'
                    ? Promise.resolve({ state: Notification.permission })
                    : originalQuery(parameters);
        """
    })

    return driver


# ─── Parser ─────────────────────────────────────────────────────────────────

def parsear_anuncio(driver: uc.Chrome, url: str) -> Anuncio:
    driver.get(url)
    anuncio = Anuncio(url=url)

    # Esperar a que cargue algo útil
    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "h1"))
        )
    except Exception:
        print("⚠️  Timeout esperando h1 — parseando igualmente...")

    # Comportamiento humano antes de leer
    espera_humana(1.5, 4.0)
    mover_raton_aleatorio()
    simular_scroll(driver)
    espera_humana(0.5, 1.5)

    # ── Captcha ───────────────────────────────────────────────────────
    if "captcha" in driver.current_url.lower() or "captcha" in driver.page_source.lower():
        print("🤖 Captcha detectado — resuélvelo manualmente y pulsa ENTER...")
        input()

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

    # ── Ubicación (barrio) ────────────────────────────────────────────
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
        # Bajar al final donde está el mapa
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        espera_humana(1.5, 3.0)

        print("🔍 Buscando imagen del mapa para extraer ubicación...")
        img_element = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "sMap"))
        )
        img_src = img_element.get_attribute("src")
        if img_src:
            query = urlparse(img_src).query
            params = parse_qs(query)
            if "center" in params:
                anuncio.ubicacion = unquote(params["center"][0])
                print(f"📍 Coordenadas: {anuncio.ubicacion}")
            else:
                # Fallback: buscar lat/lng directamente en la URL del mapa
                m_lat = re.search(r'lat[=:]([+-]?\d+\.\d+)', img_src)
                m_lng = re.search(r'lng[=:]([+-]?\d+\.\d+)', img_src)
                if m_lat and m_lng:
                    anuncio.ubicacion = f"{m_lat.group(1)},{m_lng.group(1)}"
                    print(f"📍 Coordenadas (fallback): {anuncio.ubicacion}")
    except Exception as e:
        print(f"❌ Error al extraer ubicación: {e}")

    return anuncio


# ─── Main ────────────────────────────────────────────────────────────────────

def guardar_anuncio(anuncio: Anuncio, output_path: str):
    """Añade el anuncio al JSON de salida (crea el fichero si no existe)."""
    try:
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = []

    data.append(asdict(anuncio))

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def imprimir_anuncio(anuncio: Anuncio):
    print(f"\n✅ Anuncio scrapeado:")
    print(f"   📌 {anuncio.titulo or 'N/A'}")
    print(f"   💶 {anuncio.precio or 'N/A'}  (📊 {anuncio.precio_m2 or 'N/A'})")
    print(f"   🛏  {anuncio.habitaciones or 'N/A'}  |  🚿 {anuncio.banos or 'N/A'}  |  📐 {anuncio.metros or 'N/A'}  |  🏢 {anuncio.planta or 'N/A'}")
    print(f"   📍 {anuncio.barrio or 'N/A'}")
    print(f"   🗺️  Coords: {anuncio.ubicacion or 'N/A'}")
    print(f"   🔧 {', '.join(anuncio.extras) if anuncio.extras else 'N/A'}")
    print(f"   🌿 Cert. energético: {anuncio.certificado_energetico or 'N/A'}")
    print(f"   📄 Ref: {anuncio.referencia or 'N/A'}")


def main():
    parser = argparse.ArgumentParser(description="Scraper de Idealista (anti-bot)")
    parser.add_argument("--url",          required=True, help="URL del listado de Idealista")
    parser.add_argument("--output",       default="idealista_anuncios.json")
    parser.add_argument("--sin-perfil",   action="store_true",
                        help="No usar el perfil real de Chrome (perfil limpio)")
    args = parser.parse_args()

    print(f"\n🏠 Iniciando scraper en: {args.url}")
    print("⚠️  Asegúrate de que Chrome está completamente cerrado\n")

    driver = crear_driver(usar_perfil=not args.sin_perfil)

    try:
        # ── 1. Abrir el listado principal ──────────────────────────────
        driver.get(args.url)

        try:
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "article.item"))
            )
        except Exception:
            print("⚠️  Timeout esperando artículos — continuando...")

        # Comportamiento humano en la página de listado
        espera_humana(2.0, 5.0)
        mover_raton_aleatorio()
        simular_scroll(driver, pasos=4)
        espera_humana(1.0, 3.0)

        # Captcha en listado
        if "captcha" in driver.current_url.lower() or "captcha" in driver.page_source.lower():
            print("🤖 Captcha en el listado — resuélvelo manualmente y pulsa ENTER...")
            input()

        # ── 2. Extraer URLs de los anuncios ───────────────────────────
        articles = driver.find_elements(By.CSS_SELECTOR, "article.item")
        urls_anuncios = []
        for article in articles:
            links = article.find_elements(By.CSS_SELECTOR, "a.item-link")
            if links:
                href = links[0].get_attribute("href")
                if href:
                    urls_anuncios.append(href)

        print(f"\n📋 Encontrados {len(urls_anuncios)} anuncios\n")

        # ── 3. Scrapear cada anuncio ──────────────────────────────────
        for i, anuncio_url in enumerate(urls_anuncios, 1):
            print(f"[{i}/{len(urls_anuncios)}] {anuncio_url}")

            anuncio = parsear_anuncio(driver, anuncio_url)
            guardar_anuncio(anuncio, args.output)
            imprimir_anuncio(anuncio)
            print(f"💾 Guardado en '{args.output}'")

            # Pausa entre anuncios (más larga de vez en cuando, como un humano distraído)
            if random.random() < 0.15:
                pausa = random.uniform(15, 30)
                print(f"☕ Pausa larga: {pausa:.0f}s")
                time.sleep(pausa)
            else:
                espera_humana(4.0, 12.0)

    finally:
        driver.quit()
        print("\n🏁 Driver cerrado.")


if __name__ == "__main__":
    main()