import { useState, useEffect } from "react";
import { getValuation, getAnomaly, getContext, scrapeUrl } from "../services/api";
import { EXAMPLES } from "../data/examples";

const DEFAULTS = {
  city: "Valencia", announced_price: 150000,
  sqm_built: 90, rooms: 3, bathrooms: 2, floor: "3ª", year_built: 1990,
  has_elevator: true, has_ac: true, has_terrace: false,
  has_parking: false, has_pool: false, has_doorman: false,
  has_garden: false, has_storage_room: false, has_wardrobe: true,
  latitude: 39.4699, longitude: -0.3763,
  building_floors: null, building_units: null,
  is_duplex: false, is_studio: false, is_top_floor: false,
  orientation_south: false, orientation_north: false,
  orientation_east: false, orientation_west: false,
  amenity_id: 2, cadastral_quality: 5, parking_included: false,
};

const SCRAPE_MSGS = [
  "Accediendo al anuncio...",
  "Extrayendo características...",
  "Obteniendo coordenadas...",
  "Procesando datos...",
  "Casi listo...",
];

const inputCls = "w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500";
const checkCls = "w-4 h-4 accent-emerald-500";
const Field = ({ label, children }) => (
  <div className="flex flex-col gap-1">
    <label className="text-xs text-gray-400">{label}</label>
    {children}
  </div>
);

export default function InputPanel({ onResult, onLoading, onError, loading, error, onPickLocation, pickedLocation, pickingLocation }) {
  const [url,          setUrl]          = useState("");
  const [scraping,     setScraping]     = useState(false);
  const [scrapeMsg,    setScrapeMsg]    = useState("");
  const [scrapeInfo,   setScrapeInfo]   = useState(null);
  const [form,         setForm]         = useState(DEFAULTS);
  const [showForm,     setShowForm]     = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }));

  useEffect(() => {
    if (pickedLocation) {
      set("latitude",  pickedLocation.lat);
      set("longitude", pickedLocation.lon);
      setShowForm(true);
    }
  }, [pickedLocation]);

  const handleScrape = async () => {
    if (!url.trim()) return;
    setScraping(true);
    setScrapeMsg(SCRAPE_MSGS[0]);
    onError(null);
    let idx = 0;
    const iv = setInterval(() => {
      idx = (idx + 1) % SCRAPE_MSGS.length;
      setScrapeMsg(SCRAPE_MSGS[idx]);
    }, 4000);
    try {
      const data = await scrapeUrl(url.trim());
      clearInterval(iv);
      if (data?.valuation_payload) {
        const p = data.valuation_payload;
        setForm({
          city:              p.city              ?? "Valencia",
          announced_price:   p.announced_price   ?? 150000,
          sqm_built:         p.sqm_built         ?? 90,
          rooms:             p.rooms             ?? 3,
          bathrooms:         p.bathrooms         ?? 2,
          floor:             p.floor             ?? "Bajo",
          year_built:        p.year_built        ?? 1990,
          has_elevator:      p.has_elevator      ?? false,
          has_ac:            p.has_ac            ?? false,
          has_terrace:       p.has_terrace       ?? false,
          has_parking:       p.has_parking       ?? false,
          has_pool:          p.has_pool          ?? false,
          has_doorman:       p.has_doorman       ?? false,
          has_garden:        p.has_garden        ?? false,
          has_storage_room:  p.has_storage_room  ?? false,
          has_wardrobe:      p.has_wardrobe      ?? false,
          is_duplex:         p.is_duplex         ?? false,
          is_studio:         p.is_studio         ?? false,
          is_top_floor:      p.is_top_floor      ?? false,
          latitude:          p.latitude          ?? 39.4699,
          longitude:         p.longitude         ?? -0.3763,
          amenity_id:        p.amenity_id        ?? 2,
          cadastral_quality: p.cadastral_quality ?? 5,
          built_type_1:      p.built_type_1      ?? false,
          built_type_2:      p.built_type_2      ?? false,
          built_type_3:      p.built_type_3      ?? false,
          orientation_south: p.orientation_south ?? false,
          orientation_north: p.orientation_north ?? false,
          orientation_east:  p.orientation_east  ?? false,
          orientation_west:  p.orientation_west  ?? false,
          parking_included:  p.parking_included  ?? false,
          building_floors:   p.building_floors   ?? null,
          building_units:    p.building_units    ?? null,
        });
        setScrapeInfo({ titulo: data.titulo ?? "", barrio: data.barrio ?? "", descripcion: data.descripcion ?? "" });
        setShowForm(true);
      } else {
        setForm(DEFAULTS);
        setShowForm(true);
        onError("No se pudo extraer el anuncio. Rellena los datos manualmente.");
      }
    } catch {
      clearInterval(iv);
      setForm(DEFAULTS);
      setShowForm(true);
      onError("Error al acceder al anuncio. Rellena los datos manualmente.");
    } finally {
      setScraping(false);
      setScrapeMsg("");
    }
  };

  const handleSubmit = async () => {
    onLoading(true);
    onError(null);
    try {
      const [valuation, anomaly, context] = await Promise.all([
        getValuation(form),
        getAnomaly(form),
        getContext(form.latitude, form.longitude),
      ]);
      onResult({ valuation, anomaly, context, scrapeInfo, latitude: form.latitude, longitude: form.longitude });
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

      {/* URL scraper */}
      <div className="flex flex-col gap-2">
        <p className="text-xs text-gray-500 uppercase tracking-wider font-semibold">Analizar anuncio</p>
        <div className="flex gap-2">
          <input type="text" placeholder="https://www.idealista.com/inmueble/..."
            className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500"
            value={url} onChange={e => setUrl(e.target.value)}
            onKeyDown={e => e.key === "Enter" && handleScrape()} />
          <button onClick={handleScrape} disabled={scraping || !url.trim()}
            className="px-3 py-1.5 bg-emerald-700 hover:bg-emerald-600 disabled:opacity-40 rounded text-xs font-semibold transition-colors whitespace-nowrap">
            {scraping ? "..." : "Obtener"}
          </button>
        </div>
        {scraping && (
          <div className="flex items-center gap-2 text-xs text-emerald-400">
            <span className="animate-spin">⏳</span>{scrapeMsg}
          </div>
        )}
        {scrapeInfo && !scraping && (
          <div className="bg-gray-800 rounded p-2 border border-gray-700">
            <p className="text-xs font-semibold text-white truncate">{scrapeInfo.titulo}</p>
            <p className="text-xs text-gray-400 truncate mt-0.5">{scrapeInfo.barrio}</p>
          </div>
        )}
      </div>

      {/* Toggle formulario */}
      <button onClick={() => setShowForm(v => !v)}
        className="text-xs text-gray-500 hover:text-gray-300 transition-colors flex items-center gap-1 self-start">
        {showForm ? "▾" : "▸"} {scrapeInfo ? "Revisar datos extraídos" : "Introducir datos manualmente"}
      </button>

      {showForm && (
        <>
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
            <Field label="Año construcción">
              <input type="number" className={inputCls} value={form.year_built}
                onChange={e => set("year_built", +e.target.value)} />
            </Field>
            <Field label="Ubicación">
              <button onClick={onPickLocation} type="button"
                className={`w-full px-2 py-1.5 rounded text-xs font-semibold border transition-colors
                  ${pickingLocation
                    ? "bg-emerald-700 border-emerald-500 text-white animate-pulse"
                    : "bg-gray-700 border-gray-600 text-gray-300 hover:bg-gray-600"}`}>
                {pickingLocation ? "📍 Seleccionando..." : "📍 Seleccionar en mapa"}
              </button>
              {form.latitude && form.longitude && (
                <p className="text-xs text-gray-500 mt-1">
                  {form.latitude.toFixed(5)}, {form.longitude.toFixed(5)}
                </p>
              )}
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

          {/* Datos avanzados */}
          <button onClick={() => setShowAdvanced(v => !v)}
            className="text-xs text-gray-500 hover:text-gray-300 transition-colors flex items-center gap-1 self-start">
            {showAdvanced ? "▾" : "▸"} Datos avanzados
          </button>

          {showAdvanced && (
            <div className="flex flex-col gap-3 p-3 bg-gray-800/50 rounded-lg border border-gray-700">
              <div className="grid grid-cols-2 gap-3">
                <Field label="Plantas edificio">
                  <input type="number" className={inputCls} value={form.building_floors ?? ""}
                    onChange={e => set("building_floors", e.target.value ? +e.target.value : null)} />
                </Field>
                <Field label="Unidades edificio">
                  <input type="number" className={inputCls} value={form.building_units ?? ""}
                    onChange={e => set("building_units", e.target.value ? +e.target.value : null)} />
                </Field>
                <Field label="Calidad equipamiento">
                  <select className={inputCls} value={form.amenity_id}
                    onChange={e => set("amenity_id", +e.target.value)}>
                    <option value={1}>1 — Para reformar</option>
                    <option value={2}>2 — Buen estado</option>
                    <option value={3}>3 — Reformado</option>
                    <option value={4}>4 — Lujo</option>
                  </select>
                </Field>
                <Field label="Calidad catastral (1-9)">
                  <input type="number" min={1} max={9} className={inputCls} value={form.cadastral_quality}
                    onChange={e => set("cadastral_quality", +e.target.value)} />
                </Field>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {[
                  ["Dúplex",        "is_duplex"],
                  ["Estudio",       "is_studio"],
                  ["Última planta", "is_top_floor"],
                  ["P. incluido",   "parking_included"],
                  ["Orient. Sur",   "orientation_south"],
                  ["Orient. Este",  "orientation_east"],
                  ["Orient. Oeste", "orientation_west"],
                  ["Orient. Norte", "orientation_north"],
                ].map(([label, key]) => (
                  <label key={key} className="flex items-center gap-2 text-xs text-gray-300 cursor-pointer">
                    <input type="checkbox" className={checkCls} checked={!!form[key]}
                      onChange={e => set(key, e.target.checked)} />
                    {label}
                  </label>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {error && (
        <div className="p-3 bg-red-900/40 border border-red-700 rounded text-xs text-red-300">{error}</div>
      )}

      <button onClick={handleSubmit} disabled={loading || scraping}
        className="w-full py-2.5 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 rounded font-semibold text-sm transition-colors">
        {loading ? "⏳ Analizando..." : "Analizar inmueble"}
      </button>

      {/* Ejemplos */}
      <div className="flex flex-col gap-2">
        <p className="text-xs text-gray-500 uppercase tracking-wider font-semibold">
          Ejemplos — clic para cargar
        </p>
        <div className="flex flex-col gap-1.5 max-h-64 overflow-y-auto pr-1">
          {EXAMPLES.map((ex, i) => (
            <button key={i}
              onClick={() => { setForm(ex.form); setShowForm(true); setShowAdvanced(false); }}
              className="text-left px-3 py-2 bg-gray-800 hover:bg-gray-700 border border-gray-700 hover:border-emerald-600 rounded-lg transition-colors">
              <p className="text-xs font-semibold text-white truncate">{ex.titulo}</p>
              <div className="flex items-center justify-between mt-0.5">
                <p className="text-xs text-gray-400 truncate">{ex.barrio}</p>
                <p className="text-xs text-emerald-400 font-semibold ml-2 whitespace-nowrap">
                  {new Intl.NumberFormat("es-ES", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(ex.form.announced_price)}
                </p>
              </div>
            </button>
          ))}
        </div>
      </div>

    </div>
  );
}