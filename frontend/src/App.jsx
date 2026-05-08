import { useState } from "react";
import MapView     from "./components/MapView";
import InputPanel  from "./components/InputPanel";
import ResultPanel from "./components/ResultPanel";
import "leaflet/dist/leaflet.css";

export default function App() {
  const [result,  setResult]  = useState(null);   // respuesta /valuation
  const [context, setContext] = useState(null);   // respuesta /context
  const [loading, setLoading] = useState(false);
  const [error,   setError]   = useState(null);

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-gray-950 text-white">

      {/* ── Panel izquierdo ── */}
      <div className="flex flex-col w-96 min-w-96 h-full border-r border-gray-800 overflow-y-auto">
        <header className="px-5 py-4 border-b border-gray-800 bg-gray-900">
          <h1 className="text-xl font-bold text-emerald-400">HogarIA Valencia</h1>
          <p className="text-xs text-gray-400 mt-0.5">Valoración inmobiliaria con IA explicable</p>
        </header>

        <div className="flex-1 overflow-y-auto">
          <InputPanel
            onResult={(r, ctx) => { setResult(r); setContext(ctx); setError(null); }}
            onLoading={setLoading}
            onError={setError}
          />
          {error && (
            <div className="mx-4 mt-2 p-3 bg-red-900/40 border border-red-700 rounded text-sm text-red-300">
              {error}
            </div>
          )}
          {loading && (
            <div className="flex items-center justify-center py-10 text-gray-400 text-sm">
              <span className="animate-spin mr-2">⏳</span> Analizando inmueble...
            </div>
          )}
          {result && !loading && (
            <ResultPanel result={result} context={context} />
          )}
        </div>
      </div>

      {/* ── Mapa ── */}
      <div className="flex-1 h-full">
        <MapView result={result} context={context} />
      </div>

    </div>
  );
}