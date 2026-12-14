# Nima frontend

React 19 · TypeScript · Vite 8 · Tailwind v4. Βασισμένο στο design «Nima UI» (Briefing, Νέο briefing).

## Εκκίνηση

```bash
npm install
npm run dev            # http://localhost:5173, proxy /api -> http://localhost:8000
NIMA_API=http://host:8000 npm run dev   # άλλο backend
npm run build          # dist/
```

Production: σέρβιρε το `dist/` και κάνε reverse proxy το `/api` στο FastAPI (ίδιο origin, χωρίς CORS).
Αλλιώς όρισε `VITE_API_BASE` στο build και πρόσθεσε το origin στο `CORS_ORIGINS` του backend.
Η εφαρμογή χρησιμοποιεί client-side routing: ο server πρέπει να επιστρέφει `index.html` για άγνωστα paths.

## Οθόνες

| Route | API |
|---|---|
| `/briefings` | `GET /briefings` |
| `/briefings/:id` | `GET /briefings/{id}`, `POST .../share`, `GET .../html` (εκτύπωση) |
| `/new` | `GET /topics`, `POST /briefings/generate` |
| `/sources` | `GET /sources`, `POST /ingest` |
| `/topics` | `GET /topics` |

## Κανόνες

- Τα links και οι αριθμοί παραπομπών βγαίνουν μόνο από `event.sources` (βάση). Ids που δεν υπάρχουν εκεί αγνοούνται.
- Φωτογραφίες: hotlink με `referrerpolicy=no-referrer` και «Φωτ.: <μέσο>». Αν αποτύχει η φόρτωση, η φωτογραφία κρύβεται.
- Καμία εξωτερική γραμματοσειρά ή CDN, ώστε να τρέχει on-prem/offline. Inter χρησιμοποιείται μόνο αν είναι εγκατεστημένη.

## Εκτός design (λόγω API)

- Dashboard, Άρθρα, Προγραμματισμός, Ρυθμίσεις: δεν υπάρχουν endpoints, δεν μπήκαν στο μενού.
- Νέο briefing: φίλτρο πηγών, εύρος «Από-έως», διακόπτης posts και εκτίμηση κόστους δεν υποστηρίζονται από το `POST /generate`. Η πρόοδος δείχνει χρόνο, όχι βήματα, γιατί η κλήση είναι σύγχρονη.
- «Δημοσίευση» και «+N αναδημοσιεύσεις» ανά πηγή: δεν υπάρχουν στο μοντέλο.
