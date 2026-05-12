import { BarChart, Bar, XAxis, YAxis, Tooltip, ReferenceLine, ResponsiveContainer, Cell, RadialBarChart, RadialBar } from "recharts";

const fmt    = n => new Intl.NumberFormat("es-ES", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(n);
const fmtNum = n => new Intl.NumberFormat("es-ES", { maximumFractionDigits: 0 }).format(n);
const TS     = {
  contentStyle: { background: "#1f2937", border: "1px solid #374151", borderRadius: 6, fontSize: 11, padding: "4px 8px" },
  labelStyle:   { color: "#e5e7eb", fontSize: 11 },
  itemStyle:    { color: "#e5e7eb", fontSize: 11 },
};

const VERDICT = {
  ganga:         { bg: "from-emerald-900/60 to-emerald-950", border: "border-emerald-600", badge: "bg-emerald-800 text-emerald-200", label: "🎯 GANGA" },
  precio_justo:  { bg: "from-blue-900/60 to-blue-950",      border: "border-blue-600",    badge: "bg-blue-800 text-blue-200",    label: "✅ PRECIO JUSTO" },
  sobrevalorado: { bg: "from-red-900/60 to-red-950",        border: "border-red-600",     badge: "bg-red-800 text-red-200",      label: "⚠️ SOBREVALORADO" },
};

const ANOMALY_COLORS = {
  normal:      { color: "text-emerald-400", bar: "#10b981", label: "Normal" },
  inusual:     { color: "text-yellow-400",  bar: "#f59e0b", label: "Inusual" },
  muy_inusual: { color: "text-red-400",     bar: "#ef4444", label: "Muy inusual" },
};

export default function ResultPanel({ analysis }) {
  if (!analysis) return (
    <div className="flex items-center justify-center h-full text-gray-500 text-sm p-8 text-center">
      Analiza un inmueble para ver el resultado aquí
    </div>
  );

  const { valuation: v, anomaly: a, context: ctx } = analysis;
  const verd    = VERDICT[v.verdict] ?? VERDICT.precio_justo;
  const anom    = ANOMALY_COLORS[a?.anomaly_level] ?? ANOMALY_COLORS.normal;
  const trans   = ctx?.transport?.features         ?? {};
  const edu     = ctx?.educacion?.features         ?? {};
  const verde   = ctx?.zonas_verdes?.features      ?? {};
  const arboles = ctx?.arboles_protegidos?.features ?? {};
  const barrio  = ctx?.barrio                      ?? {};

  const shapData = (v.top_factors ?? []).map(f => ({
    name: f.factor.length > 28 ? f.factor.slice(0, 26) + "…" : f.factor,
    value: f.impact_total,
    full:  f.factor,
  })).reverse();

  const maxPrice = Math.max(v.predicted_price_total, v.announced_price) * 1.05;
  const priceBars = [
    { name: "Estimado",  value: v.predicted_price_total, fill: "#10b981" },
    { name: "Anunciado", value: v.announced_price,       fill: v.deviation_pct > 0 ? "#ef4444" : "#3b82f6" },
  ];

  const anomScore  = Math.min(a?.anomaly_score ?? 0, 100);
  const radialData = [{ value: anomScore, fill: anom.bar }];

  return (
    <div className="p-4 flex flex-col gap-4">

      {/* Veredicto */}
      <div className={`rounded-xl p-4 border bg-gradient-to-br ${verd.bg} ${verd.border}`}>
        <div className="flex items-start justify-between mb-2">
          <span className={`text-xs font-bold uppercase tracking-wider px-2 py-0.5 rounded ${verd.badge}`}>
            {verd.label}
          </span>
          <span className={`text-sm font-bold ${v.deviation_pct > 0 ? "text-red-400" : "text-emerald-400"}`}>
            {v.deviation_pct > 0 ? "+" : ""}{v.deviation_pct?.toFixed(1)}%
          </span>
        </div>
        <p className="text-3xl font-bold text-white">{fmt(v.predicted_price_total)}</p>
        <p className="text-sm text-gray-300 mt-0.5">{fmtNum(v.predicted_price_sqm)} €/m²</p>
        <p className="text-xs text-gray-400 mt-2">
          Anunciado: <span className="text-white font-semibold">{fmt(v.announced_price)}</span>
          {" · "}
          Diferencia: <span className={v.deviation_pct > 0 ? "text-red-400" : "text-emerald-400"}>
            {fmt(Math.abs(v.announced_price - v.predicted_price_total))}
          </span>
        </p>
      </div>

      {/* Comparativa precios */}
      <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
        <p className="text-xs text-gray-400 uppercase tracking-wider mb-3">Precio estimado vs anunciado</p>
        <ResponsiveContainer width="100%" height={80}>
          <BarChart data={priceBars} layout="vertical" margin={{ left: 8, right: 60 }}>
            <XAxis type="number" domain={[0, maxPrice]} hide />
            <YAxis type="category" dataKey="name" tick={{ fontSize: 11, fill: "#9ca3af" }} width={65} />
            <Tooltip formatter={v => [fmt(v), "Precio"]} {...TS} />
            <Bar dataKey="value" radius={[0, 6, 6, 0]}>
              {priceBars.map((b, i) => <Cell key={i} fill={b.fill} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* SHAP */}
      <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
        <p className="text-xs text-gray-400 uppercase tracking-wider mb-1">¿Por qué este precio?</p>
        <p className="text-xs text-gray-600 mb-3">Impacto de cada factor en € totales</p>
        <ResponsiveContainer width="100%" height={shapData.length * 32 + 10}>
          <BarChart data={shapData} layout="vertical" margin={{ left: 8, right: 50 }}>
            <XAxis type="number" tick={{ fontSize: 9, fill: "#9ca3af" }}
              tickFormatter={v => `${v > 0 ? "+" : ""}${(v/1000).toFixed(0)}k`} />
            <YAxis type="category" dataKey="name" tick={{ fontSize: 9, fill: "#9ca3af" }} width={130} />
            <Tooltip
              formatter={v => [`${v > 0 ? "+" : ""}${fmt(v)}`, "Impacto"]}
              labelFormatter={(_, p) => p?.[0]?.payload?.full ?? ""}
              {...TS}
            />
            <ReferenceLine x={0} stroke="#4b5563" />
            <Bar dataKey="value" radius={[0, 4, 4, 0]}>
              {shapData.map((d, i) => <Cell key={i} fill={d.value >= 0 ? "#10b981" : "#ef4444"} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
        <p className="text-xs text-gray-600 mt-1">🟢 Sube el precio · 🔴 Lo baja</p>
      </div>

      {/* Anomalía */}
      <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
        <p className="text-xs text-gray-400 uppercase tracking-wider mb-3">Detección de anomalías</p>
        <div className="flex items-center gap-4">
          <div className="relative w-20 h-20 flex-shrink-0">
            <RadialBarChart width={80} height={80} cx={40} cy={40}
              innerRadius={24} outerRadius={38} startAngle={90} endAngle={-270}
              data={[{ value: 100 }, { value: anomScore, fill: anom.bar }]}>
              <RadialBar dataKey="value" cornerRadius={4} background={{ fill: "#374151" }} />
            </RadialBarChart>
            <div className="absolute inset-0 flex items-center justify-center">
              <span className={`text-sm font-bold ${anom.color}`}>{anomScore.toFixed(0)}</span>
            </div>
          </div>
          <div>
            <p className={`font-semibold text-sm ${anom.color}`}>{anom.label}</p>
            <p className="text-xs text-gray-400 mt-1">{a?.interpretation}</p>
          </div>
        </div>
      </div>

      {/* Barrio */}
      <div className="bg-gray-900 rounded-xl p-3 border border-gray-800">
        <p className="text-xs text-gray-400 mb-2 uppercase tracking-wider">Barrio</p>
        <div className="flex items-center justify-between">
          <span className="font-semibold text-sm">{barrio.nombre_barrio}</span>
          <span className={`text-xs px-2 py-0.5 rounded border ${
            barrio.categoria_global?.includes("Baja")  ? "bg-emerald-900 text-emerald-300 border-emerald-700" :
            barrio.categoria_global?.includes("Media") ? "bg-yellow-900 text-yellow-300 border-yellow-700" :
            "bg-red-900 text-red-300 border-red-700"
          }`}>{barrio.categoria_global || "Sin datos"}</span>
        </div>
        <div className="mt-2 grid grid-cols-3 gap-2 text-center">
          {[
            { label: "Global",     value: barrio.vulnerabilidad_global?.toFixed(1)              ?? "—" },
            { label: "Económica",  value: ctx?.model_features?.vul_ind_economico?.toFixed(1)    ?? "—" },
            { label: "Demográfica",value: ctx?.model_features?.vul_ind_demografico?.toFixed(1)  ?? "—" },
          ].map(({ label, value }) => (
            <div key={label} className="bg-gray-800 rounded p-2">
              <p className="text-sm font-bold text-white">{value}</p>
              <p className="text-xs text-gray-500">{label}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Open Data */}
      <div className="bg-gray-900 rounded-xl p-3 border border-gray-800">
        <p className="text-xs text-gray-400 mb-3 uppercase tracking-wider">Entorno Open Data Valencia</p>
        <div className="grid grid-cols-2 gap-2">
          {[
            { icon: "🚌", value: trans.n_transporte_500m ?? "—", label: "Paradas 500m",
              sub: `Metro ${trans.n_metro_500m ?? 0} · Bus ${trans.n_bus_500m ?? 0} · Bici ${trans.n_bici_500m ?? 0}`, color: "text-blue-400" },
            { icon: "🏫", value: edu.n_colegios_1km ?? "—", label: "Colegios 1km",
              sub: `${edu.n_colegios_publicos_1km ?? 0} públicos · ${edu.n_colegios_concert_1km ?? 0} conc.`, color: "text-purple-400" },
            { icon: "🌳", value: verde.m2_zona_verde_500m ? fmtNum(verde.m2_zona_verde_500m) + " m²" : "—",
              label: "Zona verde 500m", sub: `${verde.n_zonas_verdes_500m ?? 0} zonas`, color: "text-emerald-400" },
            { icon: "🌲", value: arboles.n_arboles_protegidos_500m ?? "—", label: "Árboles prot. 500m",
              sub: `${arboles.n_arboles_monumentales_500m ?? 0} monumentales`, color: "text-amber-400" },
          ].map(({ icon, value, label, sub, color }) => (
            <div key={label} className="bg-gray-800 rounded-lg p-3">
              <div className="flex items-center gap-1 mb-1">
                <span className="text-base">{icon}</span>
                <span className={`text-lg font-bold ${color}`}>{value}</span>
              </div>
              <p className="text-xs text-gray-300 font-medium">{label}</p>
              <p className="text-xs text-gray-500 mt-0.5">{sub}</p>
            </div>
          ))}
        </div>
      </div>

    </div>
  );
}