import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ReferenceLine, ResponsiveContainer, Cell } from "recharts";
import { streamExplain } from "../services/api";
import ReactMarkdown from "react-markdown";

const fmt    = n => new Intl.NumberFormat("es-ES", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(n);
const fmtNum = n => new Intl.NumberFormat("es-ES", { maximumFractionDigits: 0 }).format(n);

const VERDICT_STYLE = {
  ganga:         { bg: "bg-emerald-900/40", border: "border-emerald-600", text: "text-emerald-300", label: "🎯 GANGA" },
  precio_justo:  { bg: "bg-blue-900/40",    border: "border-blue-600",    text: "text-blue-300",    label: "✅ PRECIO JUSTO" },
  sobrevalorado: { bg: "bg-red-900/40",      border: "border-red-600",     text: "text-red-300",     label: "⚠️ SOBREVALORADO" },
};

const StatBox = ({ value, label, sub, color }) => (
  <div className="text-center">
    <p className={`text-lg font-bold ${color}`}>{value}</p>
    <p className="text-xs text-gray-400">{label}</p>
    {sub && <p className="text-xs text-gray-500">{sub}</p>}
  </div>
);

export default function ResultPanel({ analysis }) {
  const [explanation, setExplanation] = useState("");
  const [explaining,  setExplaining]  = useState(false);

  useEffect(() => {
    if (!analysis) return;
    setExplanation("");
    setExplaining(true);
    streamExplain({
      valuation:   analysis.valuation,
      anomaly:     analysis.anomaly,
      context:     analysis.context,
      scrape_info: analysis.scrapeInfo,
      is_first:    true,
      history:     [],
      message:     "",
    }, chunk => setExplanation(prev => prev + chunk))
      .finally(() => setExplaining(false));
  }, [analysis]);

  if (!analysis) return (
    <div className="flex items-center justify-center h-full text-gray-500 text-sm p-8 text-center">
      Analiza un inmueble para ver el resultado aquí
    </div>
  );

  const { valuation: v, anomaly: a, context: ctx } = analysis;
  const verdict   = VERDICT_STYLE[v.verdict] ?? VERDICT_STYLE.precio_justo;
  const shapData  = (v.shap_contributions ?? [])
    .sort((a, b) => Math.abs(b.shap_value) - Math.abs(a.shap_value))
    .slice(0, 8)
    .map(c => ({ name: c.label, value: +c.shap_value.toFixed(0) }))
    .reverse();

  const trans   = ctx?.transport?.features   ?? {};
  const edu     = ctx?.educacion?.features   ?? {};
  const verde   = ctx?.zonas_verdes?.features ?? {};
  const arboles = ctx?.arboles_protegidos?.features ?? {};
  const barrio  = ctx?.barrio ?? {};

  return (
    <div className="p-4 flex flex-col gap-4">

      {/* Veredicto */}
      <div className={`rounded-xl p-4 border ${verdict.bg} ${verdict.border}`}>
        <p className={`text-xs font-bold uppercase tracking-wider mb-1 ${verdict.text}`}>{verdict.label}</p>
        <p className="text-2xl font-bold text-white">{fmt(v.predicted_price_total)}</p>
        <p className="text-sm text-gray-300 mt-1">{fmtNum(v.predicted_price_sqm)} €/m²</p>
        <div className="flex gap-4 mt-2 text-xs text-gray-400">
          <span>Anunciado: {fmt(v.announced_price)}</span>
          <span className={v.deviation_pct > 0 ? "text-red-400" : "text-emerald-400"}>
            {v.deviation_pct > 0 ? "+" : ""}{v.deviation_pct?.toFixed(1)}%
          </span>
        </div>
      </div>

      {/* Anomalía */}
      {a?.is_anomaly && (
        <div className="bg-yellow-900/30 border border-yellow-700 rounded-xl p-3">
          <p className="text-xs font-bold text-yellow-300 uppercase">⚡ Anomalía detectada</p>
          <p className="text-xs text-yellow-200 mt-1">{a.interpretation}</p>
        </div>
      )}

      {/* Barrio */}
      <div className="bg-gray-900 rounded-xl p-3 border border-gray-800">
        <p className="text-xs text-gray-400 mb-1 uppercase tracking-wider">Barrio</p>
        <div className="flex items-center justify-between">
          <span className="font-semibold text-sm">{barrio.nombre_barrio}</span>
          <span className={`text-xs px-2 py-0.5 rounded border ${
            barrio.categoria_global?.includes("Baja")  ? "bg-emerald-900 text-emerald-300 border-emerald-700" :
            barrio.categoria_global?.includes("Media") ? "bg-yellow-900 text-yellow-300 border-yellow-700" :
            "bg-red-900 text-red-300 border-red-700"
          }`}>{barrio.categoria_global || "Sin datos"}</span>
        </div>
      </div>

      {/* Open Data */}
      <div className="bg-gray-900 rounded-xl p-3 border border-gray-800">
        <p className="text-xs text-gray-400 mb-3 uppercase tracking-wider">Entorno Open Data</p>
        <div className="grid grid-cols-2 gap-3">
          <StatBox value={trans.n_transporte_500m ?? "—"} label="Paradas 500m"
            sub={`Metro: ${trans.n_metro_500m ?? 0} · Bus: ${trans.n_bus_500m ?? 0}`} color="text-blue-400" />
          <StatBox value={edu.n_colegios_1km ?? "—"} label="Colegios 1km"
            sub={`Públicos: ${edu.n_colegios_publicos_1km ?? 0}`} color="text-purple-400" />
          <StatBox value={verde.m2_zona_verde_500m ? fmtNum(verde.m2_zona_verde_500m) : "—"} label="m² verde 500m"
            sub={`${verde.n_zonas_verdes_500m ?? 0} zonas`} color="text-emerald-400" />
          <StatBox value={arboles.n_arboles_protegidos_500m ?? "—"} label="Árboles prot. 500m"
            sub={`${arboles.n_arboles_monumentales_500m ?? 0} monumentales`} color="text-amber-400" />
        </div>
      </div>

      {/* SHAP */}
      {shapData.length > 0 && (
        <div className="bg-gray-900 rounded-xl p-3 border border-gray-800">
          <p className="text-xs text-gray-400 mb-3 uppercase tracking-wider">Impacto en precio (€/m²)</p>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={shapData} layout="vertical" margin={{ left: 8, right: 24 }}>
              <XAxis type="number" tick={{ fontSize: 9, fill: "#9ca3af" }} tickFormatter={v => `${v > 0 ? "+" : ""}${v}`} />
              <YAxis type="category" dataKey="name" tick={{ fontSize: 9, fill: "#9ca3af" }} width={120} />
              <Tooltip
                formatter={v => [`${v > 0 ? "+" : ""}${v} €/m²`, "Impacto"]}
                contentStyle={{ background: "#1f2937", border: "1px solid #374151", borderRadius: 8 }}
                labelStyle={{ color: "#e5e7eb" }}
              />
              <ReferenceLine x={0} stroke="#4b5563" />
              <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                {shapData.map((d, i) => <Cell key={i} fill={d.value >= 0 ? "#10b981" : "#ef4444"} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <p className="text-xs text-gray-600 mt-1">Verde = sube · Rojo = baja</p>
        </div>
      )}

      {/* Explicación LLM */}
      <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
        <p className="text-xs text-gray-400 mb-3 uppercase tracking-wider">
          Análisis IA {explaining && <span className="text-emerald-400 animate-pulse">● generando...</span>}
        </p>
        {explanation ? (
          <div className="text-sm text-gray-200 leading-relaxed prose prose-invert prose-sm max-w-none">
            <ReactMarkdown>{explanation}</ReactMarkdown>
          </div>
        ) : (
          <div className="text-xs text-gray-500 animate-pulse">Generando análisis...</div>
        )}
      </div>

    </div>
  );
}
