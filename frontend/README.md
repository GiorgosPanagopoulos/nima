# Nima frontend

React 19 · TypeScript · Vite 8 · Tailwind v4. Βασισμένο στο design «Nima UI». Εγκαθίσταται ως PWA σε κινητό και desktop, με σκούρο και φωτεινό θέμα.

## Εκκίνηση

```bash
npm install
npm run dev            # http://localhost:5173, proxy /api -> http://127.0.0.1:8000
NIMA_API=http://host:8000 npm run dev   # άλλο backend
npm run build          # dist/
```

Το default target είναι `127.0.0.1` και όχι `localhost`: σε macOS το Node λύνει το `localhost` σε `::1` (IPv6), ενώ το uvicorn ακούει μόνο σε IPv4, οπότε το proxy επέστρεφε Bad Gateway.

Production: σέρβιρε το `dist/` και κάνε reverse proxy το `/api` στο FastAPI (ίδιο origin, χωρίς CORS).
Αλλιώς όρισε `VITE_API_BASE` στο build και πρόσθεσε το origin στο `CORS_ORIGINS` του backend.
Η εφαρμογή χρησιμοποιεί client-side routing: ο server πρέπει να επιστρέφει `index.html` για άγνωστα paths.

## Οθόνες

| Route | API |
|---|---|
| `/briefings` | `GET /briefings` |
| `/briefings/:id` | `GET /briefings/{id}`, `POST .../share`, `GET .../html` (εκτύπωση) |
| `/new` | `GET /topics`, `POST /briefings/generate`, `GET /jobs/{id}` (polled; add `?debug=1` to see pipeline stages) |
| `/following` | `GET/POST/DELETE /follows`, `POST /follows/{id}/seen`, `POST /follows/check` |
| `/topics` | `GET /topics`, `GET/PUT /preferences` |
| `/notifications` | `GET/PUT /preferences`, `GET /config`, `POST /digest/run` |
| `/sources` | `GET /sources`, `POST /ingest` |

## Κανόνες

- Τα links και οι αριθμοί παραπομπών βγαίνουν μόνο από `event.sources` (βάση). Ids που δεν υπάρχουν εκεί αγνοούνται.
- Φωτογραφίες: hotlink με `referrerpolicy=no-referrer` και «Φωτ.: <μέσο>». Αν αποτύχει η φόρτωση, η φωτογραφία κρύβεται.
- Καμία εξωτερική γραμματοσειρά ή CDN, ώστε να τρέχει on-prem/offline. Inter χρησιμοποιείται μόνο αν είναι εγκατεστημένη.

## Mobile / PWA

- `public/manifest.webmanifest`, εικονίδια στο `public/icons/`, service worker στο `public/sw.js` (μόνο στο production build).
- Offline: app shell και τα τελευταία briefings που άνοιξες (network first, cache fallback). Οι φωτογραφίες των μέσων δεν αποθηκεύονται.
- Στο κινητό: κάτω μπάρα πλοήγησης, κουμπιά τουλάχιστον 44px, safe areas για iPhone.
- Εγκατάσταση: «Προσθήκη στην αρχική οθόνη» (iOS Safari) ή «Install app» (Chrome/Android). Χρειάζεται HTTPS εκτός από `localhost`.

## Κίνηση

Animations μόνο με CSS (καμία βιβλιοθήκη). Όλα σβήνουν με `prefers-reduced-motion`.
