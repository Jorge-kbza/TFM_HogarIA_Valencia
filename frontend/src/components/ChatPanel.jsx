import { useEffect, useRef, useState } from "react";
import { streamExplain } from "../services/api";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export default function ChatPanel({ analysis }) {
  const [history,  setHistory]  = useState([]);
  const [input,    setInput]    = useState("");
  const [loading,  setLoading]  = useState(false);
  const bottomRef = useRef(null);

  // Generar explicación inicial cuando llega un nuevo análisis
  useEffect(() => {
    if (!analysis) return;
    setHistory([]);
    setLoading(true);
    setHistory([{ role: "assistant", content: "" }]);
    streamExplain({
      valuation:   analysis.valuation,
      anomaly:     analysis.anomaly,
      context:     analysis.context,
      scrape_info: analysis.scrapeInfo,
      is_first:    true,
      history:     [],
      message:     "",
    }, chunk => {
      setHistory(h => {
        const updated = [...h];
        updated[0] = { role: "assistant", content: updated[0].content + chunk };
        return updated;
      });
    }).finally(() => setLoading(false));
  }, [analysis]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [history]);

  if (!analysis) return (
    <div className="flex items-center justify-center h-full text-gray-500 text-sm p-8 text-center">
      Analiza un inmueble para poder chatear sobre él
    </div>
  );

  const sendMessage = async () => {
    if (!input.trim() || loading) return;
    const userMsg = input.trim();
    setInput("");

    const newHistory = [...history, { role: "user", content: userMsg }];
    setHistory(newHistory);
    setLoading(true);

    // Añadir mensaje vacío del asistente que iremos rellenando
    setHistory(h => [...h, { role: "assistant", content: "" }]);

    try {
      await streamExplain({
        valuation:   analysis.valuation,
        anomaly:     analysis.anomaly,
        context:     analysis.context,
        scrape_info: analysis.scrapeInfo,
        is_first:    false,
        history:     newHistory,
        message:     userMsg,
      }, chunk => {
        setHistory(h => {
          const updated = [...h];
          updated[updated.length - 1] = {
            role: "assistant",
            content: updated[updated.length - 1].content + chunk,
          };
          return updated;
        });
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full">

      {/* Contexto del inmueble */}
      {analysis.scrapeInfo?.titulo && (
        <div className="px-4 pt-3 pb-2 border-b border-gray-800 flex-shrink-0">
          <p className="text-xs text-gray-400 truncate">{analysis.scrapeInfo.titulo}</p>
          <p className="text-xs text-emerald-400 font-semibold">
            {new Intl.NumberFormat("es-ES", { style: "currency", currency: "EUR", maximumFractionDigits: 0 })
              .format(analysis.valuation?.predicted_price_total ?? 0)}
            {" · "}
            {analysis.valuation?.verdict === "ganga" ? "🎯 Ganga" :
             analysis.valuation?.verdict === "precio_justo" ? "✅ Precio justo" : "⚠️ Sobrevalorado"}
          </p>
        </div>
      )}

      {/* Mensajes */}
      <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-3">
        {history.length === 0 && (
          <div className="text-xs text-gray-500 text-center mt-4">
            Pregúntame lo que quieras sobre este inmueble
            <div className="mt-3 flex flex-col gap-2">
              {[
                "¿Cuánto debería ofrecer?",
                "¿Qué tal está el barrio?",
                "¿Merece la pena si necesita reforma?",
                "¿Cuál sería la hipoteca aproximada?",
              ].map(q => (
                <button key={q} onClick={() => setInput(q)}
                  className="text-xs text-emerald-400 hover:text-emerald-300 border border-gray-700 hover:border-emerald-700 rounded px-3 py-1.5 transition-colors text-left">
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {history.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[85%] rounded-xl px-3 py-2 text-sm leading-relaxed ${
              msg.role === "user"
                ? "bg-emerald-700 text-white rounded-br-sm"
                : "bg-gray-800 text-gray-200 rounded-bl-sm"
            }`}>
              {msg.role === "assistant" ? (
                <div className="prose prose-invert prose-sm max-w-none">
                  <ReactMarkdown>{msg.content || "…"}</ReactMarkdown>
                </div>
              ) : msg.content}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="p-3 border-t border-gray-800 flex gap-2 flex-shrink-0">
        <input
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === "Enter" && sendMessage()}
          placeholder="Pregunta sobre el inmueble..."
          className="flex-1 bg-gray-800 border border-gray-700 rounded px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
          disabled={loading}
        />
        <button
          onClick={sendMessage}
          disabled={loading || !input.trim()}
          className="px-3 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 rounded text-sm font-semibold transition-colors"
        >
          {loading ? "…" : "→"}
        </button>
      </div>
    </div>
  );
}