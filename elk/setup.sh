#!/bin/bash
set -e

echo "Esperando Elasticsearch..."
until curl -s "http://elasticsearch:9200/_cluster/health" | grep -q '"status":"green"\|"status":"yellow"'; do
  sleep 2
done

echo "Eliminando data streams previos..."
curl -s -X DELETE "http://elasticsearch:9200/_data_stream/inmovaloria-events-*" || true

echo "Creando index template..."
curl -s -X PUT "http://elasticsearch:9200/_index_template/inmovaloria-events" \
  -H "Content-Type: application/json" \
  -d @/setup/template.json

echo "Esperando Kibana..."
until curl -s "http://kibana:5601/api/status" | grep -q '"level":"available"'; do
  sleep 3
done

echo "Creando Data View en Kibana..."
curl -s -X POST "http://kibana:5601/api/data_views/data_view" \
  -H "Content-Type: application/json" \
  -H "kbn-xsrf: true" \
  -d '{
    "data_view": {
      "title": "inmovaloria-events-*",
      "name": "Inmovaloria Events",
      "timeFieldName": "@timestamp"
    }
  }'

echo "Setup completado."