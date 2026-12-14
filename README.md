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

## Θεματικές

Ο χρήστης διαλέγει ποιες θεματικές ακολουθεί (σελίδα Θεματικές στο UI, αποθηκεύεται στη βάση). Το «Γενικά» (`match_all: true`) δεν φιλτράρει: παίρνει τα σημαντικότερα γεγονότα της περιόδου από όλες τις πηγές. Νέες θεματικές προστίθενται στο `topics.yaml`.

## Briefing με email

1. Συμπλήρωσε τα `SMTP_*` στο `.env` (π.χ. Gmail: `smtp.gmail.com`, port 587, app password).
2. Στο UI, Ειδοποιήσεις: παραλήπτες, ώρες αποστολής, θεματικές, «μόνο αν υπάρχει είδηση υψηλής σημασίας».
3. Αποστολή:
   - άμεσα από κάθε briefing («Αποστολή με email») ή με `python -m app.cli digest`,
   - προγραμματισμένα με `SCHEDULER_ENABLED=true` στο API, ή με ξεχωριστή διεργασία `python -m app.cli scheduler`, ή με cron που τρέχει `digest`.

Κάθε ώρα αποστολής καταγράφεται στη βάση, ώστε ένα restart να μη στείλει το ίδιο briefing δύο φορές.

## Παρακολούθηση είδησης

Με «Παρακολούθηση» σε ένα γεγονός, το Nima κρατά το κέντρο (centroid) των embeddings των πηγών του. Σε κάθε ingest (και κάθε `FOLLOW_CHECK_MINUTES` όταν τρέχει ο scheduler) τα νέα άρθρα με ομοιότητα πάνω από `FOLLOW_THRESHOLD` προστίθενται ως εξελίξεις. Εμφανίζονται στη σελίδα «Παρακολουθώ» και, αν είναι ρυθμισμένο το SMTP, στέλνεται email. Δεν γίνεται κλήση LLM.

## Εικόνες

Κάθε γεγονός παίρνει φωτογραφία από την πρώτη πηγή που έχει (RSS media). Αν καμία δεν έχει, διαβάζεται το `og:image` της σελίδας του άρθρου (`OG_IMAGE_FALLBACK`). Η εικόνα φορτώνεται από το site του μέσου με «Φωτ.: <μέσο>» και δεν αποθηκεύεται.

## Ρύθμιση

`TOPIC_THRESHOLD` και `EVENT_THRESHOLD` στο `.env`. Τρέξε το `inspect`: αν γεγονότα σπάνε σε πολλά clusters, κατέβασε το `EVENT_THRESHOLD`. Αν ενώνονται άσχετα γεγονότα, ανέβασέ το.

## Tests

```bash
pytest -q
```
