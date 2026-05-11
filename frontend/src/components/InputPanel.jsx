import { useState } from "react";
import { getValuation, getContext, scrapeUrl } from "../services/api";

const DEFAULTS = {
  city: "Valencia", announced_price: 150000,
  sqm_built: 90, rooms: 3, bathrooms: 2, floor: "3ª",
  has_elevator: true, has_ac: true, has_terrace: false,
  has_parking: false, has_pool: false, has_doorman: false,
  has_garden: false, has_storage_room: false, has_wardrobe: true,
  latitude: 39.4699, longitude: -0.3763,
};

const LOADING_MSGS = [
  "Accediendo al anuncio...",
  "Extrayendo características del inmueble...",
  "Obteniendo coordenadas...",
  "Casi listo...",
];

const Field = ({ label, children }) => (
  <div className="flex flex-col gap-1">
    <label className="text-xs text-gray-400">{label}</label>
    {children}
  </div>
);

const inputCls = "bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500";
const checkCls = "w-4 h-4 accent-emerald-500";

export default function InputPanel({ onResult, onLoading, onError }) {
  const [url,        setUrl]        = useState("");
  const [scraping,   setScraping]   = useState(false);
  const [scrapeMsg,  setScrapeMsg]  = useState("");
  const [scrapeInfo, setScrapeInfo] = useState(null); // {titulo, barrio, descripcion}
  const [form,       setForm]       = useState(DEFAULTS);
  const [showForm,   setShowForm]   = useState(false);

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }));

  // ── Scraping ──────────────────────────────────────────────────────────────
  const handleScrape = async () => {
    if (!url.trim()) return;
    setScraping(true);
    setScrapeMsg(LOADING_MSGS[0]);
    onError(null);

    // Rotar mensajes de carga
    let msgIdx = 0;
    const interval = setInterval(() => {
      msgIdx = (msgIdx + 1) % LOADING_MSGS.length;
      setScrapeMsg(LOADING_MSGS[msgIdx]);
    }, 4000);

    try {
      const data = await scrapeUrl(url.trim());
      clearInterval(interval);

      if (data?.valuation_payload) {
        // Rellenar formulario con datos scrapeados
        const p = data.valuation_payload;
        setForm({
          city:             p.city            ?? "Valencia",
          announced_price:  p.announced_price ?? 150000,
          sqm_built:        p.sqm_built       ?? 90,
          rooms:            p.rooms           ?? 3,
          bathrooms:        p.bathrooms       ?? 2,
          floor:            p.floor           ?? "Bajo",
          has_elevator:     p.has_elevator    ?? false,
          has_ac:           p.has_ac          ?? false,
          has_terrace:      p.has_terrace     ?? false,
          has_parking:      p.has_parking     ?? false,
          has_pool:         p.has_pool        ?? false,
          has_doorman:      p.has_doorman     ?? false,
          has_garden:       p.has_garden      ?? false,
          has_storage_room: p.has_storage_room ?? false,
          has_wardrobe:     p.has_wardrobe    ?? false,
          is_duplex:        p.is_duplex       ?? false,
          is_studio:        p.is_studio       ?? false,
          is_top_floor:     p.is_top_floor    ?? false,
          latitude:         p.latitude        ?? 39.4699,
          longitude:        p.longitude       ?? -0.3763,
          amenity_id:       p.amenity_id      ?? 2,
          cadastral_quality: p.cadastral_quality ?? 5,
          built_type_1:     p.built_type_1    ?? false,
          built_type_2:     p.built_type_2    ?? false,
          built_type_3:     p.built_type_3    ?? false,
          orientation_south: p.orientation_south ?? false,
          orientation_north: p.orientation_north ?? false,
          orientation_east:  p.orientation_east  ?? false,
          orientation_west:  p.orientation_west  ?? false,
          parking_included:  p.parking_included  ?? false,
        });
        setScrapeInfo({
          titulo:      data.titulo      ?? "",
          barrio:      data.barrio      ?? "",
          descripcion: data.descripcion ?? "",
        });
        setShowForm(true);
      } else {
        // Scraper falló — mostrar formulario vacío con aviso
        setForm(DEFAULTS);
        setShowForm(true);
        onError("No se pudo extraer el anuncio automáticamente. Rellena los datos manualmente.");
      }
    } catch {
      clearInterval(interval);
      setForm(DEFAULTS);
      setShowForm(true);
      onError("Error al acceder al anuncio. Rellena los datos manualmente.");
    } finally {
      setScraping(false);
      setScrapeMsg("");
    }
  };

  // ── Análisis ──────────────────────────────────────────────────────────────
  const handleSubmit = async () => {
    onLoading(true);
    onError(null);
    try {
      const [valuation, ctx] = await Promise.all([
        getValuation(form),
        getContext(form.latitude, form.longitude),
      ]);
      onResult(
        { ...valuation, latitude: form.latitude, longitude: form.longitude, _scrapeInfo: scrapeInfo },
        ctx
      );
    } catch (e) {
      const detail = e?.response?.data?.detail;
      const msg = Array.isArray(detail)
        ? detail.map(d => d.msg).join(", ")
        : typeof detail === "string" ? detail : "Error conectando con la API";
      onError(msg);
    } finally {
      onLoading(false);
    }
  };

  return (
    <div className="p-4 flex flex-col gap-4">

      {/* ── URL scraper ── */}
      <div className="flex flex-col gap-2">
        <p className="text-xs text-gray-500 uppercase tracking-wider font-semibold">
          Analizar anuncio de Idealista
        </p>
        <div className="flex gap-2">
          <input
            type="text"
            placeholder="https://www.idealista.com/inmueble/..."
            className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500"
            value={url}
            onChange={e => setUrl(e.target.value)}
            onKeyDown={e => e.key === "Enter" && handleScrape()}
          />
          <button
            onClick={handleScrape}
            disabled={scraping || !url.trim()}
            className="px-3 py-1.5 bg-emerald-700 hover:bg-emerald-600 disabled:opacity-40 rounded text-xs font-semibold transition-colors whitespace-nowrap"
          >
            {scraping ? "..." : "Obtener"}
          </button>
        </div>

        {/* Mensaje de carga del scraper */}
        {scraping && (
          <div className="flex items-center gap-2 text-xs text-emerald-400 py-2">
            <span className="animate-spin">⏳</span>
            <span>{scrapeMsg}</span>
          </div>
        )}

        {/* Info del anuncio scrapeado */}
        {scrapeInfo && !scraping && (
          <div className="bg-gray-800 rounded p-2 border border-gray-700">
            <p className="text-xs font-semibold text-white truncate">{scrapeInfo.titulo}</p>
            <p className="text-xs text-gray-400 truncate mt-0.5">{scrapeInfo.barrio}</p>
          </div>
        )}
      </div>

      {/* ── Formulario (siempre visible pero colapsable) ── */}
      <div>
        <button
          onClick={() => setShowForm(v => !v)}
          className="text-xs text-gray-500 hover:text-gray-300 transition-colors flex items-center gap-1"
        >
          {showForm ? "▾" : "▸"} {scrapeInfo ? "Revisar datos extraídos" : "Introducir datos manualmente"}
        </button>
      </div>

      {showForm && (
        <>
          <p className="text-xs text-gray-500 uppercase tracking-wider font-semibold -mb-2">
            Datos del inmueble
          </p>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Precio anunciado (€)">
              <input type="number" className={inputCls} value={form.announced_price}
                onChange={e => set("announced_price", +e.target.value)} />
            </Field>
            <Field label="Ciudad">
              <select className={inputCls} value={form.city} onChange={e => set("city", e.target.value)}>
                <option>Valencia</option>
              </select>
            </Field>
            <Field label="m² construidos">
              <input type="number" className={inputCls} value={form.sqm_built}
                onChange={e => set("sqm_built", +e.target.value)} />
            </Field>
            <Field label="Habitaciones">
              <input type="number" className={inputCls} value={form.rooms}
                onChange={e => set("rooms", +e.target.value)} />
            </Field>
            <Field label="Baños">
              <input type="number" className={inputCls} value={form.bathrooms}
                onChange={e => set("bathrooms", +e.target.value)} />
            </Field>
            <Field label="Planta">
              <input type="text" className={inputCls} value={form.floor}
                onChange={e => set("floor", e.target.value)} />
            </Field>
            <Field label="Latitud">
              <input type="number" step="0.0001" className={inputCls} value={form.latitude}
                onChange={e => set("latitude", +e.target.value)} />
            </Field>
            <Field label="Longitud">
              <input type="number" step="0.0001" className={inputCls} value={form.longitude}
                onChange={e => set("longitude", +e.target.value)} />
            </Field>
          </div>

          <div className="grid grid-cols-2 gap-2">
            {[
              ["Ascensor",    "has_elevator"],
              ["Aire acond.", "has_ac"],
              ["Terraza",     "has_terrace"],
              ["Parking",     "has_parking"],
              ["Piscina",     "has_pool"],
              ["Portero",     "has_doorman"],
              ["Jardín",      "has_garden"],
              ["Trastero",    "has_storage_room"],
              ["Armarios",    "has_wardrobe"],
            ].map(([label, key]) => (
              <label key={key} className="flex items-center gap-2 text-sm text-gray-300 cursor-pointer">
                <input type="checkbox" className={checkCls} checked={!!form[key]}
                  onChange={e => set(key, e.target.checked)} />
                {label}
              </label>
            ))}
          </div>
        </>
      )}

      <button
        onClick={handleSubmit}
        disabled={scraping}
        className="w-full py-2.5 bg-emerald-600 hover:bg-emerald-500 active:bg-emerald-700 disabled:opacity-40 rounded font-semibold text-sm transition-colors"
      >
        Analizar inmueble
      </button>
    </div>
  );
}