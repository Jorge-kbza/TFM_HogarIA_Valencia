import { BarChart, Bar, XAxis, YAxis, Tooltip, ReferenceLine, ResponsiveContainer, Cell } from "recharts";

const fmt = n => new Intl.NumberFormat("es-ES", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(n);
const fmtM2 = n => new Intl.NumberFormat("es-ES", { maximumFractionDigits: 0 }).format(n);

const VulBadge = ({ cat }) => {
  const colors = {
    "Vulnerabilidad Baja":  "bg-emerald-900 text-emerald-300 border-emerald-700",
    "Vulnerabilidad Media": "bg-yellow-900 text-yellow-300 border-yellow-700",
    "Vulnerabilidad Alta":  "bg-red-900 text-red-300 border-red-700",
  };
  return (
    <span className={`text-xs px-2 py-0.5 rounded border ${colors[cat] || "bg-gray-800 text-gray-400 border-gray-700"}`}>
      {cat || "Sin datos"}
    </span>
  );
};

export default function ResultPanel({ result, context }) {
  if (!result) return null;

  const price      = result.predicted_price_total ?? result.predicted_price ?? 0;
  const priceM2    = result.predicted_price_sqm ?? 0;
  const shapValues = result.shap_contributions
    ? Object.fromEntries(result.shap_contributions.map(c => [c.label, c.shap_value]))
    : {};

  // Preparar datos SHAP — top 8 por valor absoluto
  const shapData = Object.entries(shapValues)
    .map(([k, v]) => ({ name: k, value: +v.toFixed(0) }))
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
    .slice(0, 8)
    .reverse();

  const arboles = context?.arboles_protegidos?.features;

  
  const barrio = context?.barrio;
  const trans  = context?.transport?.features;
  const edu    = context?.educacion?.features;
  const verde  = context?.zonas_verdes?.features;

  return (
    <div className="p-4 flex flex-col gap-5 border-t border-gray-800">

      {/* ── Precio ── */}
      <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
        <p className="text-xs text-gray-400 mb-1">Valoración estimada</p>
        <p className="text-3xl font-bold text-emerald-400">{fmt(price)}</p>
        <p className="text-sm text-gray-400 mt-1">{fmtM2(priceM2)} €/m²</p>
      </div>

      {/* ── Barrio ── */}
      {barrio && (
        <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
          <p className="text-xs text-gray-400 mb-2 uppercase tracking-wider">Barrio</p>
          <div className="flex items-center justify-between">
            <span className="font-semibold">{barrio.nombre_barrio}</span>
            <VulBadge cat={barrio.categoria_global} />
          </div>
          <p className="text-xs text-gray-500 mt-1">
            Índice vulnerabilidad global: {barrio.vulnerabilidad_global}
          </p>
        </div>
      )}

      {/* ── Contexto Open Data ── */}
      {trans && (
        <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
          <p className="text-xs text-gray-400 mb-3 uppercase tracking-wider">Entorno Open Data</p>
          <div className="grid grid-cols-2 gap-2 text-center">
            <div>
              <p className="text-lg font-bold text-blue-400">{trans.n_transporte_500m}</p>
              <p className="text-xs text-gray-400">Paradas 500m</p>
            </div>
            <div>
              <p className="text-lg font-bold text-purple-400">{edu?.n_colegios_1km ?? "—"}</p>
              <p className="text-xs text-gray-400">Colegios 1km</p>
            </div>
            <div>
              <p className="text-lg font-bold text-emerald-400">
                {verde ? fmtM2(verde.m2_zona_verde_500m) : "—"}
              </p>
              <p className="text-xs text-gray-400">m² verde 500m</p>
            </div>
            <div>
              <p className="text-lg font-bold text-amber-500">{arboles?.n_arboles_protegidos_500m ?? "—"}</p>
              <p className="text-xs text-gray-400">Árboles prot. 500m</p>
            </div>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-2 text-center text-xs text-gray-500">
            <span>Metro: {trans.n_metro_500m} · Bus: {trans.n_bus_500m}</span>
            <span>Públicos: {edu?.n_colegios_publicos_1km ?? "—"}</span>
            <span>{verde?.n_zonas_verdes_500m ?? "—"} zonas</span>
            <span>Monumentales: {arboles?.n_arboles_monumentales_500m ?? "—"}</span>
          </div>
        </div>
      )}

      {/* ── SHAP ── */}
      {shapData.length > 0 && (
        <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
          <p className="text-xs text-gray-400 mb-3 uppercase tracking-wider">
            ¿Por qué este precio? (impacto en €/m²)
          </p>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={shapData} layout="vertical" margin={{ left: 8, right: 24 }}>
              <XAxis type="number" tick={{ fontSize: 10, fill: "#9ca3af" }} tickFormatter={v => `${v > 0 ? "+" : ""}${v}`} />
              <YAxis type="category" dataKey="name" tick={{ fontSize: 10, fill: "#9ca3af" }} width={110} />
              <Tooltip
                formatter={v => [`${v > 0 ? "+" : ""}${v} €/m²`, "Impacto"]}
                contentStyle={{ background: "#1f2937", border: "1px solid #374151", borderRadius: 8 }}
                labelStyle={{ color: "#e5e7eb" }}
              />
              <ReferenceLine x={0} stroke="#4b5563" />
              <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                {shapData.map((d, i) => (
                  <Cell key={i} fill={d.value >= 0 ? "#10b981" : "#ef4444"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <p className="text-xs text-gray-600 mt-1">Verde = sube el precio · Rojo = lo baja</p>
        </div>
      )}

    </div>
  );
}