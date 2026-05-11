import { useState } from "react";
import MapView     from "./components/MapView";
import InputPanel  from "./components/InputPanel";
import ResultPanel from "./components/ResultPanel";
import ChatPanel   from "./components/ChatPanel";
import "leaflet/dist/leaflet.css";

const TABS = [
  { id: "input",  label: "🔍 Analizar"  },
  { id: "result", label: "📊 Resultado" },
  { id: "chat",   label: "💬 Chat"      },
];

export default function App() {
  const [tab,       setTab]       = useState("input");
  const [analysis,  setAnalysis]  = useState(null);  // {valuation, anomaly, context, scrapeInfo}
  const [loading,   setLoading]   = useState(false);
  const [error,     setError]     = useState(null);

  const handleResult = (data) => {
    setAnalysis(data);
    setTab("result");
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-gray-950 text-white">

      {/* ── Panel izquierdo con tabs ── */}
      <div className="relative flex h-full" style={{ width: "400px", minWidth: "400px" }}>

        {/* Contenido del tab */}
        <div className="flex flex-col w-full h-full border-r border-gray-800 bg-gray-950 overflow-hidden">

          {/* Header */}
          <header className="px-5 py-3 border-b border-gray-800 bg-gray-900 flex-shrink-0">
            <h1 className="text-lg font-bold text-emerald-400">HogarIA Valencia</h1>
            <p className="text-xs text-gray-400">Valoración inmobiliaria con IA explicable</p>
          </header>

          {/* Tab content */}
          <div className="flex-1 overflow-y-auto">
            {tab === "input" && (
              <InputPanel
                onResult={handleResult}
                onLoading={setLoading}
                onError={setError}
                loading={loading}
                error={error}
              />
            )}
            {tab === "result" && (
              <ResultPanel analysis={analysis} />
            )}
            {tab === "chat" && (
              <ChatPanel analysis={analysis} />
            )}
          </div>
        </div>

        {/* Tabs verticales que sobresalen por la derecha */}
        <div className="absolute right-0 top-1/2 -translate-y-1/2 translate-x-full flex flex-col gap-1 z-10">
          {TABS.map(t => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              disabled={t.id !== "input" && !analysis}
              className={`
                px-3 py-2 text-xs font-semibold rounded-r-lg border-l-0 transition-all whitespace-nowrap
                ${tab === t.id
                  ? "bg-emerald-600 text-white border border-emerald-500"
                  : "bg-gray-800 text-gray-400 border border-gray-700 hover:bg-gray-700 hover:text-white"}
                ${t.id !== "input" && !analysis ? "opacity-30 cursor-not-allowed" : ""}
              `}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* ── Mapa ── */}
      <div className="flex-1 h-full">
        <MapView analysis={analysis} />
      </div>

    </div>
  );
}