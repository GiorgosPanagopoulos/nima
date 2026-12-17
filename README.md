# Νήμα (Nima)

RSS από ελληνικά sites → τοπικά embeddings → ομαδοποίηση ανά γεγονός → σύνθεση με LLM → briefing με παραπομπές και links στα πρωτότυπα άρθρα. Προαιρετικά, έτοιμα posts για LinkedIn, Facebook και X.

## Εκκίνηση

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # βάλε ANTHROPIC_API_KEY
docker compose up -d mongo

python -m app.cli check-sources # ποια feeds δουλεύουν
python -m app.cli ingest
python -m app.cli inspect       # clusters και topics χωρίς LLM, για ρύθμιση thresholds
python -m app.cli brief --hours 24 --topics greek-turkish,defence,east-med-naval
uvicorn app.api:app --reload    # http://localhost:8000/docs
```

Την πρώτη φορά κατεβαίνει το embedding model (~470 MB).

## Τοπική εκτέλεση (on-prem/offline)

Στο `.env`:

```
LLM_PROVIDER=openai_compat
OPENAI_BASE_URL=http://<llm-server>:11434/v1
LLM_MODEL=qwen2.5:14b-instruct
SOCIAL_SHARING_ENABLED=false
HF_HUB_OFFLINE=1
```

Το embedding model αντιγράφεται από πριν στο `~/.cache/huggingface`. Ο κώδικας δεν αλλάζει. Δεν χρησιμοποιείται Atlas Vector Search, οπότε δουλεύει και με τοπική MongoDB.

## Σχεδιαστικές αποφάσεις

- **Links**: δεν τα γράφει ποτέ το LLM. Επιστρέφει μόνο `a1, a2...`, τα ids που δεν υπήρχαν στο input απορρίπτονται, και τα URL έρχονται από τη βάση.
- **Ανεξάρτητες πηγές**: κείμενα που είναι ίδια ή σχεδόν ίδια (wire copy του ΑΠΕ) μετράνε για μία πηγή.
- **Prompt injection**: τα κείμενα των άρθρων γίνονται escape και μπαίνουν σε tags που δηλώνονται ως untrusted.
- **Γεγονός / Εκτίμηση / Σχολιασμός**: κάθε εξέλιξη έχει label και τις δικές της παραπομπές.
- **Κοινοποίηση**: με share intents, όχι μέσω API. Στο X το κείμενο προσυμπληρώνεται. Στο LinkedIn και στο Facebook το κουμπί αντιγράφει το κείμενο και ανοίγει το παράθυρο κοινοποίησης, όπου κάνεις paste. Το link του post οδηγεί στο πρώτο μέσο που δημοσίευσε την είδηση.

## Ερώτηση και αναζήτηση

- `GET /api/v1/search?q=...&hours=168`: υβριδική κατάταξη (e5 cosine + ποσοστό λέξεων της ερώτησης στο κείμενο). Οι αναδημοσιεύσεις έχουν κοινό `origin_group` και στο UI εμφανίζονται ως μία εγγραφή.
- `POST /api/v1/ask` `{question, hours}`: παίρνει τα `ASK_TOP_K` πιο σχετικά άρθρα και ζητά από το LLM απάντηση σε προτάσεις, καθεμία με label (γεγονός/εκτίμηση/σχολιασμός) και `a1, a2...`. Τα ids γίνονται αριθμημένες παραπομπές `[1]`, `[2]` με URL από τη βάση. Προτάσεις χωρίς έγκυρη παραπομπή απορρίπτονται. Αν δεν βρεθεί κανένα σχετικό άρθρο, το LLM δεν καλείται.
- Ρύθμιση: `SEARCH_MIN_SCORE` (default 0.78) και `SEARCH_KEYWORD_WEIGHT` (0.15). Αν η αναζήτηση φέρνει άσχετα, ανέβασε το `SEARCH_MIN_SCORE`.
- Η αναζήτηση γίνεται στη μνήμη πάνω στα άρθρα της περιόδου. Για πολύ μεγάλο αρχείο, το επόμενο βήμα είναι vector index στη MongoDB.

## Ρύθμιση

`TOPIC_THRESHOLD` και `EVENT_THRESHOLD` στο `.env`. Τρέξε το `inspect`: αν γεγονότα σπάνε σε πολλά clusters, κατέβασε το `EVENT_THRESHOLD`. Αν ενώνονται άσχετα γεγονότα, ανέβασέ το.

## Tests

```bash
pytest -q
```
