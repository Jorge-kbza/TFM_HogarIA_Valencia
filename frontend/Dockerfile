# ── Stage 1: Build ───────────────────────────────────────────────────────────
FROM node:20-alpine AS builder

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .

# Variables de entorno para producción
ARG VITE_API_URL=http://161.97.160.212:81
ARG VITE_SCRAPE_URL=http://161.97.160.212:8001
ENV VITE_API_URL=$VITE_API_URL
ENV VITE_SCRAPE_URL=$VITE_SCRAPE_URL

RUN npm run build

# ── Stage 2: Serve ────────────────────────────────────────────────────────────
FROM nginx:alpine

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80