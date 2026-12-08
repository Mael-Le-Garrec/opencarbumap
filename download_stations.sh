#!/bin/bash
# Overpass rejects curl's default User-Agent (406). --fail + temp file: never overwrite a good stations.json with an error page.
curl -sS --fail --retry 5 --retry-delay 30 -A "opencarbumap/1.0" --output stations.json.tmp 'https://z.overpass-api.de/api/interpreter?data=%5Bout%3Ajson%5D%3B%28nwr%5B%22ref%3AFR%3Aprix-carburants%22%5D%28area%3A3601403916%29%3B%29%3Bout%20tags%20center%3B' \
  && mv stations.json.tmp stations.json
