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
  const [tab,             setTab]             = useState("input");
  const [analysis,        setAnalysis]        = useState(null);
  const [loading,         setLoading]         = useState(false);
  const [error,           setError]           = useState(null);
  const [pickingLocation, setPickingLocation] = useState(false);
  const [pickedLocation,  setPickedLocation]  = useState(null);

  const handleResult = (data) => {
    setAnalysis(data);
    setTab("result");
  };

  const handleLocationPicked = (lat, lon) => {
    setPickedLocation({ lat, lon });
    setPickingLocation(false);
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-gray-950 text-white">

      {/* Panel izquierdo */}
      <div className="relative flex h-full" style={{ width: "400px", minWidth: "400px" }}>
        <div className="flex flex-col w-full h-full border-r border-gray-800 bg-gray-950 overflow-hidden">

          <header className="px-5 py-3 border-b border-gray-800 bg-gray-900 flex-shrink-0">
            <h1 className="text-lg font-bold text-emerald-400">InmovalorIA Valencia</h1>
            <p className="text-xs text-gray-400">Valoración inmobiliaria con IA explicable</p>
          </header>

          {/* Banner modo selección */}
          {pickingLocation && (
            <div className="px-4 py-2 bg-emerald-800 border-b border-emerald-600 flex items-center justify-between flex-shrink-0">
              <span className="text-xs text-emerald-100">📍 Haz clic en el mapa para seleccionar la ubicación</span>
              <button onClick={() => setPickingLocation(false)}
                className="text-xs text-emerald-300 hover:text-white">✕ Cancelar</button>
            </div>
          )}

          <div className="flex-1 overflow-hidden relative">
            <div className={`absolute inset-0 overflow-y-auto ${tab !== "input" ? "hidden" : ""}`}>
              <InputPanel
                onResult={handleResult}
                onLoading={setLoading}
                onError={setError}
                loading={loading}
                error={error}
                onPickLocation={() => setPickingLocation(true)}
                pickedLocation={pickedLocation}
                pickingLocation={pickingLocation}
              />
            </div>
            <div className={`absolute inset-0 overflow-y-auto ${tab !== "result" ? "hidden" : ""}`}>
              <ResultPanel analysis={analysis} />
            </div>
            <div className={`absolute inset-0 flex flex-col ${tab !== "chat" ? "hidden" : ""}`}>
              <ChatPanel analysis={analysis} />
            </div>
          </div>
        </div>

        {/* Tabs verticales */}
        <div className="absolute right-0 top-16 translate-x-full flex flex-col gap-1 z-[1001]">
          {TABS.map(t => (
            <button key={t.id} onClick={() => setTab(t.id)}
              disabled={t.id !== "input" && !analysis}
              className={`px-3 py-2 text-xs font-semibold rounded-r-lg transition-all whitespace-nowrap
                ${tab === t.id
                  ? "bg-emerald-600 text-white border border-emerald-500"
                  : "bg-gray-800 text-gray-400 border border-gray-700 hover:bg-gray-700 hover:text-white"}
                ${t.id !== "input" && !analysis ? "opacity-30 cursor-not-allowed" : ""}`}>
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Mapa */}
      <div className="flex-1 h-full">
        <MapView
          analysis={analysis}
          pickingLocation={pickingLocation}
          onLocationPicked={handleLocationPicked}
        />
      </div>

    </div>
  );
}