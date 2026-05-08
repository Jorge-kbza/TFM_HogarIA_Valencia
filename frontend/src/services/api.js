import axios from "axios";

const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
const api  = axios.create({ baseURL: BASE, timeout: 30000 });

export async function getValuation(payload) {
  const { data } = await api.post("/api/v1/valuation", payload);
  return data;
}

export async function getContext(lat, lon) {
  const { data } = await api.get("/api/v1/context", { params: { lat, lon } });
  return data;
}

export async function getAnomaly(payload) {
  const { data } = await api.post("/api/v1/anomaly", payload);
  return data;
}