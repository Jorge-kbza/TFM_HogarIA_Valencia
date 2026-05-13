import RAW from "./idealista_anuncios.json";

function parseCoords(ubicacion) {
  if (!ubicacion) return { latitude: 39.4699, longitude: -0.3763 };
  try {
    const [lat, lon] = ubicacion.split(",").map(s => parseFloat(s.trim()));
    return { latitude: lat, longitude: lon };
  } catch { return { latitude: 39.4699, longitude: -0.3763 }; }
}

function parsePrice(texto) {
  if (!texto) return 150000;
  return parseInt(texto.replace(/[^\d]/g, "")) || 150000;
}

function parseMetros(texto) {
  if (!texto) return 90;
  const m = texto.match(/(\d+)\s*m²/);
  return m ? parseInt(m[1]) : 90;
}

function parseNum(texto) {
  if (!texto) return null;
  const m = texto.match(/(\d+)/);
  return m ? parseInt(m[1]) : null;
}

function parsePlanta(texto) {
  if (!texto) return "Bajo";
  const t = texto.toLowerCase();
  if (t.includes("sótano") || t.includes("sotano")) return "Sótano";
  if (t.includes("ático") || t.includes("atico")) return "Ático";
  if (t.includes("baja") || t.includes("bajo")) return "Bajo";
  const m = texto.match(/(\d+)[ªº]/);
  return m ? `${m[1]}ª` : "Bajo";
}

function parseYearBuilt(extras) {
  for (const e of extras) {
    const m = e.match(/construido en (\d{4})/i);
    if (m) return parseInt(m[1]);
  }
  return 1970;
}

function has(extras, ...keywords) {
  const text = extras.join(" ").toLowerCase();
  return keywords.some(k => text.includes(k.toLowerCase()));
}

function parseBarrioShort(barrio) {
  if (!barrio) return "Valencia";
  const m = barrio.match(/Barrio ([^,]+)/);
  return m ? m[1] : barrio.split(",")[0];
}

export const EXAMPLES = RAW.map(r => {
  const extras = r.extras || [];
  const coords = parseCoords(r.ubicacion);
  return {
    titulo: r.titulo,
    barrio: parseBarrioShort(r.barrio),
    form: {
      city:              "Valencia",
      announced_price:   parsePrice(r.precio),
      sqm_built:         parseMetros(r.metros),
      rooms:             parseNum(r.habitaciones) ?? 3,
      bathrooms:         parseNum(r.banos) ?? 1,
      floor:             parsePlanta(r.planta),
      year_built:        parseYearBuilt(extras),
      has_elevator:      has(extras, "con ascensor"),
      has_ac:            has(extras, "aire acondicionado"),
      has_terrace:       has(extras, "terraza"),
      has_parking:       has(extras, "garaje", "parking", "plaza de"),
      has_storage_room:  has(extras, "trastero"),
      has_wardrobe:      has(extras, "armarios empotrados", "armarios"),
      has_pool:          has(extras, "piscina"),
      has_doorman:       has(extras, "conserjería", "conserje", "portero"),
      has_garden:        has(extras, "jardín", "jardin"),
      is_duplex:         has(extras, "dúplex", "duplex"),
      is_studio:         false,
      is_top_floor:      has(extras, "ático", "atico", "última planta"),
      orientation_south: has(extras, "sur"),
      orientation_north: has(extras, "norte"),
      orientation_east:  has(extras, "este"),
      orientation_west:  has(extras, "oeste"),
      amenity_id:        has(extras, "lujo", "alta gama") ? 4
                       : has(extras, "reformado", "rehabilitado") ? 3
                       : has(extras, "para reformar") ? 1 : 2,
      cadastral_quality: 5,
      parking_included:  has(extras, "incluida en el precio"),
      building_floors:   null,
      building_units:    null,
      built_type_1:      false,
      built_type_2:      true,
      built_type_3:      false,
      ...coords,
    },
  };
});