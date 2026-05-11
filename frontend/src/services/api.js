import axios from "axios";

const BASE       = import.meta.env.VITE_API_URL       || "http://localhost:8000";
const SCRAPE_BASE = import.meta.env.VITE_SCRAPE_URL   || "http://161.97.160.212:8000";

const api       = axios.create({ baseURL: BASE,        timeout: 60000 });
const scrapeApi = axios.create({ baseURL: SCRAPE_BASE, timeout: 60000 });

export async function getValuation(payload) {
  const { data } = await api.post("/api/v1/valuation", payload);
  return data;
}

export async function getContext(lat, lon) {
  const { data } = await api.get("/api/v1/context", { params: { lat, lon } });
  return data;
}

export async function scrapeUrl(url) {
  const { data } = await scrapeApi.post("/api/v1/scrape", { url });
  return data;
}
