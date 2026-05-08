import { useState } from "react";
import { getValuation, getContext } from "../services/api";

const DEFAULTS = {
  city: "Valencia", announced_price: 150000,
  sqm_built: 90, rooms: 3, bathrooms: 2, floor: "3ª",
  has_elevator: true, has_ac: true, has_terrace: false,
  has_parking: false, has_pool: false, has_doorman: false,
  has_garden: false, has_storage_room: false, has_wardrobe: true,
  latitude: 39.4699, longitude: -0.3763,
};

const Field = ({ label, children }) => (
  <div className="flex flex-col gap-1">
    <label className="text-xs text-gray-400">{label}</label>
    {children}
  </div>
);

const inputCls = "bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-500";
const checkCls = "w-4 h-4 accent-emerald-500";

export default function InputPanel({ onResult, onLoading, onError }) {
  const [form, setForm] = useState(DEFAULTS);

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }));

  const handleSubmit = async () => {
    onLoading(true);
    onError(null);
    try {
      const [valuation, ctx] = await Promise.all([
        getValuation(form),
        getContext(form.latitude, form.longitude),
      ]);
      onResult({ ...valuation, latitude: form.latitude, longitude: form.longitude }, ctx);
    } catch (e) {
      const detail = e?.response?.data?.detail;
      const msg = Array.isArray(detail)
        ? detail.map(d => d.msg).join(", ")
        : typeof detail === "string"
        ? detail
        : "Error conectando con la API";
      onError(msg);
    } finally {
      onLoading(false);
    }
  };

  return (
    <div className="p-4 flex flex-col gap-4">
      <p className="text-xs text-gray-500 uppercase tracking-wider font-semibold">Datos del inmueble</p>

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

      {/* Extras booleanos */}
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
            <input type="checkbox" className={checkCls} checked={form[key]}
              onChange={e => set(key, e.target.checked)} />
            {label}
          </label>
        ))}
      </div>

      <button
        onClick={handleSubmit}
        className="w-full py-2.5 bg-emerald-600 hover:bg-emerald-500 active:bg-emerald-700 rounded font-semibold text-sm transition-colors"
      >
        Analizar inmueble
      </button>
    </div>
  );
}