import { useEffect, useState } from "react";
import { MapContainer, TileLayer, Marker, Popup, CircleMarker, Circle, useMap } from "react-leaflet";
import L from "leaflet";

// Fix icono por defecto de Leaflet con Vite
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  iconUrl:       "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  shadowUrl:     "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
});

const HOME_ICON = new L.Icon({
  iconUrl: "https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-green.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
  iconSize: [25, 41], iconAnchor: [12, 41], popupAnchor: [1, -34],
});

const LAYER_COLORS = {
  emt:       "#3b82f6",
  fgv:       "#8b5cf6",
  valenbisi: "#f59e0b",
};

// Componente para mover el mapa al pin del inmueble
function FlyTo({ lat, lon }) {
  const map = useMap();
  useEffect(() => {
    if (lat && lon) map.flyTo([lat, lon], 15, { duration: 1.2 });
  }, [lat, lon]);
  return null;
}

export default function MapView({ result, context }) {
  const [layers, setLayers] = useState({ transport: true, education: true, green: true, trees: true });

  const lat = result?.latitude  ?? 39.4699;
  const lon = result?.longitude ?? -0.3763;
  const hasResult = !!result;

  const toggleLayer = k => setLayers(l => ({ ...l, [k]: !l[k] }));

  const transportPts = context?.transport?.puntos   ?? [];
  const colegiosPts  = context?.educacion?.centros  ?? [];

  return (
    <div className="relative w-full h-full">

      {/* Toggle capas */}
      <div className="absolute top-3 right-3 z-[1000] flex flex-col gap-1.5">
        {[
          ["transport", "🚌 Transporte", "bg-blue-600"],
          ["education", "🏫 Colegios",   "bg-purple-600"],
          ["green",     "🌳 Zonas verdes","bg-emerald-600"],
          ["trees",     "🌲 Árboles prot.","bg-amber-700"],
        ].map(([key, label, color]) => (
          <button
            key={key}
            onClick={() => toggleLayer(key)}
            className={`px-3 py-1.5 rounded text-xs font-medium shadow transition-opacity ${color} ${layers[key] ? "opacity-100" : "opacity-40"}`}
          >
            {label}
          </button>
        ))}
      </div>

      <MapContainer
        center={[39.4699, -0.3763]}
        zoom={13}
        style={{ width: "100%", height: "100%" }}
        zoomControl={false}
      >
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"
          attribution='&copy; <a href="https://carto.com/">CARTO</a>'
        />

        {hasResult && <FlyTo lat={lat} lon={lon} />}

        {/* Pin del inmueble */}
        {hasResult && (
          <Marker position={[lat, lon]} icon={HOME_ICON}>
            <Popup>
              <div className="text-sm font-semibold">📍 Inmueble analizado</div>
              {result.predicted_price && (
                <div className="text-emerald-600 font-bold">
                  {new Intl.NumberFormat("es-ES", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(result.predicted_price)}
                </div>
              )}
            </Popup>
          </Marker>
        )}

        {/* Árboles protegidos */}
        {layers.trees && (context?.arboles_protegidos?.puntos ?? []).map((a, i) => (
          <CircleMarker
            key={`a-${i}`}
            center={[a.lat, a.lon]}
            radius={6}
            pathOptions={{ color: "#92400e", fillColor: "#b45309", fillOpacity: 0.85, weight: 1.5 }}
          >
            <Popup><span className="text-xs">🌲 {a.especie}<br /><span className="text-gray-500">{a.proteccion}</span></span></Popup>
          </CircleMarker>
        ))}

        {/* Zonas verdes — centroides de parques cercanos */}
        {layers.green && (context?.zonas_verdes?.puntos ?? []).map((z, i) => (
          <CircleMarker
            key={`g-${i}`}
            center={[z.lat, z.lon]}
            radius={7}
            pathOptions={{ color: "#16a34a", fillColor: "#22c55e", fillOpacity: 0.7, weight: 1.5 }}
          >
            <Popup><span className="text-xs">🌳 {z.nombre}</span></Popup>
          </CircleMarker>
        ))}

        {/* Paradas de transporte */}
        {layers.transport && transportPts.map((p, i) => (
          <CircleMarker
            key={`t-${i}`}
            center={[p.lat ?? lat, p.lon ?? lon]}
            radius={6}
            pathOptions={{ color: LAYER_COLORS[p.tipo] ?? "#3b82f6", fillColor: LAYER_COLORS[p.tipo] ?? "#3b82f6", fillOpacity: 0.8 }}
          >
            <Popup><span className="text-xs">{p.tipo?.toUpperCase()} — {p.nombre}</span></Popup>
          </CircleMarker>
        ))}

        {/* Colegios */}
        {layers.education && colegiosPts.map((c, i) => (
          <CircleMarker
            key={`e-${i}`}
            center={[c.lat ?? lat, c.lon ?? lon]}
            radius={5}
            pathOptions={{ color: "#8b5cf6", fillColor: "#8b5cf6", fillOpacity: 0.8 }}
          >
            <Popup><span className="text-xs">🏫 {c.nombre}<br />{c.regimen}</span></Popup>
          </CircleMarker>
        ))}

      </MapContainer>
    </div>
  );
}