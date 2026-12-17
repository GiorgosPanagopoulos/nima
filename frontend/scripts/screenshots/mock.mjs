// Sample API responses for the README screenshots. Fictional stories, real outlet names, freely licensed photos.
import { readFileSync } from "node:fs";

const here = (f) => new URL(f, import.meta.url);
const catalog = JSON.parse(readFileSync(here("catalog.json"), "utf8"));
const photos = JSON.parse(readFileSync(here("photos.json"), "utf8"));
const photo = (key) => {
  const p = photos.find((x) => x.key === key);
  if (!p) throw new Error(`unknown photo ${key}`);
  return p.url;
};

const DAY = "2026-12-17";
const at = (hhmm) => `${DAY}T${hhmm}:00+02:00`;
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-");
const SITES = Object.fromEntries(catalog.sources.map((s) => [s.name, s.url]));

let seq = 0;
/** A cited article. `img` is a photo key, or null for an article without a photo. */
const src = (source_name, title, time, img) => {
  seq += 1;
  return {
    article_id: `a${String(seq).padStart(3, "0")}`,
    source_name,
    title,
    url: `${SITES[source_name]}/sample/${seq}-${slug(title).slice(0, 40)}`,
    published_at: at(time),
    image_url: img ? photo(img) : null,
  };
};

const shareFor = (title, url) => ({
  url,
  posts: {
    x: `${title}. Τι γράφουν τα μέσα, με πηγές:`,
    linkedin: `${title}.\n\nΣύνοψη από πολλές πηγές, με παραπομπή σε κάθε πρωτότυπο άρθρο.`,
    facebook: `${title}. Δείτε τι αναφέρουν τα μέσα και πού συμφωνούν.`,
  },
  intents: {
    x: `https://x.com/intent/post?url=${encodeURIComponent(url)}`,
    linkedin: `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`,
    facebook: `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}`,
  },
});

/** Build an event; the first source with a photo becomes the event photo, as in app/briefing.py. */
const event = ({ title, summary, importance, independent, sources, devs, common = [], diff = [], analysis, assessment }) => {
  const ids = sources.map((s) => s.article_id);
  const id = (i) => ids[i];
  return {
    synthesis: {
      title,
      summary,
      importance,
      key_developments: devs.map(([kind, text, cites]) => ({ kind, text, article_ids: cites.map(id) })),
      common_points: common,
      differences_between_sources: diff,
      analysis,
      assessment,
      source_article_ids: ids,
    },
    sources,
    independent_sources: independent,
    image: sources.find((s) => s.image_url) ?? null,
    share: shareFor(title, sources[0].url),
  };
};

const navtex = event({
  title: "Νέα NAVTEX για έρευνες στο Αιγαίο",
  summary: "Η Άγκυρα εξέδωσε NAVTEX για ερευνητικές εργασίες στο κεντρικό Αιγαίο έως τις 24 Δεκεμβρίου. Η Αθήνα απάντησε με αντι-NAVTEX και διάβημα.",
  importance: "high",
  independent: 4,
  sources: [
    src("ΕΡΤ News", "Νέα τουρκική NAVTEX στο κεντρικό Αιγαίο", "07:10", "navy"),
    src("Καθημερινή", "Αντι-NAVTEX και διάβημα από την Αθήνα", "07:45", "aegean"),
    src("Πρώτο Θέμα", "Τι προβλέπει η νέα NAVTEX και πού εκτείνεται", "08:05", null),
    src("in.gr", "ΥΠΕΞ: Η NAVTEX δεν παράγει έννομα αποτελέσματα", "08:20", "aegean"),
    src("Defense News", "Turkey issues new Aegean survey notice", "08:40", "navy"),
  ],
  devs: [
    ["fact", "Εκδόθηκε NAVTEX για ερευνητικές εργασίες στο κεντρικό Αιγαίο, με ισχύ έως τις 24 Δεκεμβρίου.", [0, 2]],
    ["fact", "Το Υπουργείο Εξωτερικών εξέδωσε αντι-NAVTEX και προχώρησε σε διάβημα.", [1, 3]],
    ["estimate", "Κατά διπλωματικές πηγές, δεν αναμένεται έξοδος ερευνητικού σκάφους πριν από τα Χριστούγεννα.", [1]],
    ["commentary", "Αρθρογράφος χαρακτηρίζει την κίνηση «δοκιμή αντοχών» πριν από τη νέα συνάντηση των υπουργών.", [2]],
  ],
  common: ["Όλες οι πηγές συμφωνούν στην περιοχή και στη διάρκεια της NAVTEX."],
  diff: ["Η ΕΡΤ το παρουσιάζει ως τυπική ενέργεια, το Πρώτο Θέμα ως κλιμάκωση."],
  analysis: "Η NAVTEX έρχεται λίγες ημέρες πριν από την προγραμματισμένη επαφή των υπουργών Εξωτερικών.",
  assessment: "Πιθανή χρήση ως διαπραγματευτικό χαρτί, χωρίς ενδείξεις άμεσης επιχειρησιακής κλιμάκωσης.",
});

const contacts = event({
  title: "Στις 9 Ιανουαρίου η συνάντηση των υφυπουργών Εξωτερικών",
  summary: "Ο νέος γύρος του πολιτικού διαλόγου Ελλάδας και Τουρκίας ορίστηκε για τις αρχές Ιανουαρίου στην Αθήνα.",
  importance: "medium",
  independent: 3,
  sources: [
    src("Ναυτεμπορική", "Ορίστηκε ο νέος γύρος πολιτικού διαλόγου", "09:30", "parliament"),
    src("CNN Greece", "Πολιτικός διάλογος: τι θα συζητηθεί τον Ιανουάριο", "09:50", "parliament"),
    src("Καθημερινή", "Η ατζέντα της συνάντησης στην Αθήνα", "10:15", null),
  ],
  devs: [
    ["fact", "Η συνάντηση ορίστηκε για τις 9 Ιανουαρίου στην Αθήνα.", [0, 1]],
    ["estimate", "Στην ατζέντα αναμένεται να μπουν τα μέτρα οικοδόμησης εμπιστοσύνης.", [2]],
  ],
  common: ["Ημερομηνία και τόπος της συνάντησης."],
  diff: ["Το CNN Greece αναφέρει και οικονομική ατζέντα, η Καθημερινή όχι."],
  analysis: "Το κανάλι διαλόγου παραμένει ανοιχτό παρά τη NAVTEX.",
  assessment: "Χαμηλή πιθανότητα ακύρωσης της συνάντησης.",
});

const digitalCard = event({
  title: "Ψηφίστηκε το νομοσχέδιο για την ψηφιακή κάρτα εργασίας",
  summary: "Η Βουλή ψήφισε την επέκταση της ψηφιακής κάρτας σε λιανεμπόριο και εστίαση από τον Μάρτιο.",
  importance: "medium",
  independent: 3,
  sources: [
    src("ΕΡΤ News", "Υπερψηφίστηκε το νομοσχέδιο του υπουργείου Εργασίας", "06:40", "vouli"),
    src("in.gr", "Ψηφιακή κάρτα: ποιους αφορά από τον Μάρτιο", "07:05", "vouli"),
    src("Ναυτεμπορική", "Τι αλλάζει για τις επιχειρήσεις", "07:30", null),
  ],
  devs: [
    ["fact", "Το νομοσχέδιο ψηφίστηκε επί της αρχής από την πλειοψηφία.", [0]],
    ["fact", "Η επέκταση ισχύει από 1η Μαρτίου για λιανεμπόριο και εστίαση.", [1, 2]],
    ["commentary", "Εργοδοτικοί φορείς ζητούν μεταβατική περίοδο.", [2]],
  ],
  analysis: "Συνέχεια της σταδιακής επέκτασης του μέτρου ανά κλάδο.",
  assessment: "Αναμένονται διευκρινιστικές εγκύκλιοι πριν από την έναρξη.",
});

const ecb = event({
  title: "ΕΚΤ: αμετάβλητα τα επιτόκια, σήμα για μείωση την άνοιξη",
  summary: "Η Ευρωπαϊκή Κεντρική Τράπεζα κράτησε τα επιτόκια σταθερά και άφησε ανοιχτό το ενδεχόμενο μείωσης το επόμενο τρίμηνο.",
  importance: "medium",
  independent: 4,
  sources: [
    src("Ναυτεμπορική", "Αμετάβλητα τα επιτόκια της ΕΚΤ", "15:20", "ecb"),
    src("DW", "EZB lässt Leitzins unverändert", "15:25", "ecb"),
    src("Politico Europe", "ECB holds rates, eyes spring cut", "15:40", null),
    src("Καθημερινή", "Τι σημαίνει η απόφαση για τα δάνεια", "16:10", "ecb"),
  ],
  devs: [
    ["fact", "Το επιτόκιο αποδοχής καταθέσεων παρέμεινε στο 2%.", [0, 1]],
    ["estimate", "Οι αγορές τιμολογούν μείωση κατά 25 μονάδες βάσης τον Απρίλιο.", [2]],
    ["commentary", "Αναλυτές βλέπουν πιο ήπιο τόνο από τον Οκτώβριο.", [3]],
  ],
  common: ["Η απόφαση ήταν αναμενόμενη."],
  diff: ["Το Politico δίνει μεγαλύτερη έμφαση στον πληθωρισμό υπηρεσιών."],
  analysis: "Ο πληθωρισμός κινείται κοντά στον στόχο, η ανάπτυξη παραμένει αδύναμη.",
  assessment: "Μείωση την άνοιξη είναι το βασικό σενάριο.",
});

const storm = event({
  title: "Κακοκαιρία: έκτακτα μέτρα σε τρεις περιφέρειες",
  summary: "Έντονες βροχές και θυελλώδεις άνεμοι αναμένονται έως την Παρασκευή. Κλειστά σχολεία σε περιοχές της Αττικής και της Εύβοιας.",
  importance: "high",
  independent: 3,
  sources: [
    src("ΕΡΤ News", "Έκτακτο δελτίο επιδείνωσης καιρού", "05:50", "storm"),
    src("Πρώτο Θέμα", "Πού θα μείνουν κλειστά τα σχολεία", "06:30", "storm"),
    src("CNN Greece", "Τι προβλέπει το νέο δελτίο της ΕΜΥ", "07:00", null),
  ],
  devs: [
    ["fact", "Η ΕΜΥ εξέδωσε έκτακτο δελτίο έως την Παρασκευή.", [0, 2]],
    ["fact", "Κλειστά σχολεία σε τρεις δήμους της Αττικής και στη Βόρεια Εύβοια.", [1]],
  ],
  analysis: "Τρίτο έκτακτο δελτίο μέσα στον Δεκέμβριο.",
  assessment: "Πιθανά προβλήματα σε ακτοπλοΐα και οδικό δίκτυο.",
});

const port = event({
  title: "Ρεκόρ διακίνησης εμπορευματοκιβωτίων στον Πειραιά",
  summary: "Το λιμάνι ξεπέρασε τα 5,4 εκατ. TEU σε ετήσια βάση, με αύξηση στις μεταφορτώσεις.",
  importance: "low",
  independent: 2,
  sources: [
    src("Ναυτεμπορική", "Νέο ρεκόρ για το λιμάνι του Πειραιά", "11:10", "port"),
    src("in.gr", "Πειραιάς: αύξηση στις μεταφορτώσεις", "11:40", "port"),
  ],
  devs: [["fact", "Η διακίνηση ξεπέρασε τα 5,4 εκατ. TEU.", [0, 1]]],
  analysis: "Η αύξηση οφείλεται κυρίως στις μεταφορτώσεις.",
  assessment: "Εξάρτηση από τις ροές της Ερυθράς Θάλασσας.",
});

const summit = event({
  title: "Σύνοδος Κορυφής: συμφωνία για το ευρωπαϊκό ταμείο άμυνας",
  summary: "Οι ηγέτες της ΕΕ συμφώνησαν στο πλαίσιο κοινής χρηματοδότησης αμυντικών προγραμμάτων για την περίοδο 2027-2030.",
  importance: "high",
  independent: 4,
  sources: [
    src("Politico Europe", "EU leaders back joint defence fund", "01:30", "brussels"),
    src("BBC World", "EU agrees defence funding framework", "02:10", "brussels"),
    src("Καθημερινή", "Τι κερδίζει η Ελλάδα από το ταμείο άμυνας", "06:00", null),
    src("DW", "EU-Gipfel einigt sich auf Verteidigungsfonds", "02:30", "brussels"),
  ],
  devs: [
    ["fact", "Συμφωνία για κοινό ταμείο με ορίζοντα 2027-2030.", [0, 1, 3]],
    ["estimate", "Η Ελλάδα εκτιμάται ότι θα διεκδικήσει χρηματοδότηση για αντι-drone συστήματα.", [2]],
  ],
  common: ["Το πλαίσιο εγκρίθηκε ομόφωνα."],
  diff: ["Το BBC αναφέρει επιφυλάξεις δύο κρατών για το ύψος."],
  analysis: "Πρώτη φορά κοινή χρηματοδότηση αυτής της κλίμακας.",
  assessment: "Οι λεπτομέρειες κατανομής θα κρίνουν το αποτέλεσμα.",
});

const lng = event({
  title: "Επέκταση του σταθμού LNG στη Ρεβυθούσα",
  summary: "Εγκρίθηκε η αύξηση της δυναμικότητας αποθήκευσης, με ολοκλήρωση το 2028.",
  importance: "medium",
  independent: 2,
  sources: [
    src("Ναυτεμπορική", "Πράσινο φως για την επέκταση της Ρεβυθούσας", "12:00", "lng"),
    src("Καθημερινή", "Ρεβυθούσα: η νέα δυναμικότητα και ο ρόλος στην περιοχή", "12:40", "lng"),
  ],
  devs: [
    ["fact", "Εγκρίθηκε η επέκταση με ορίζοντα το 2028.", [0]],
    ["estimate", "Αναβαθμίζεται ο ρόλος της Ελλάδας ως κόμβου για τα Βαλκάνια.", [1]],
  ],
  analysis: "Μέρος του σχεδίου διαφοροποίησης προμηθειών.",
  assessment: "Χρονοδιάγραμμα εφικτό, εφόσον δεν υπάρξουν προσφυγές.",
});

const wind = event({
  title: "Πρώτος διαγωνισμός για υπεράκτια αιολικά",
  summary: "Η ΕΔΕΥΕΠ ανακοίνωσε τον πρώτο πιλοτικό διαγωνισμό για υπεράκτιο αιολικό πάρκο.",
  importance: "low",
  independent: 2,
  sources: [
    src("ΕΡΤ News", "Ξεκινά ο πρώτος διαγωνισμός για υπεράκτια αιολικά", "13:10", "wind"),
    src("in.gr", "Υπεράκτια αιολικά: οι περιοχές και ο χρονοδιάγραμμα", "13:30", "wind"),
  ],
  devs: [["fact", "Ανακοινώθηκε πιλοτικός διαγωνισμός.", [0, 1]]],
  analysis: "Πρώτο βήμα του εθνικού προγράμματος υπεράκτιων αιολικών.",
  assessment: "Οι πρώτες εγκαταστάσεις δεν αναμένονται πριν από το 2030.",
});

const exercise = event({
  title: "Ολοκληρώθηκε η πολυεθνική ναυτική άσκηση στη Μεσόγειο",
  summary: "Φρεγάτες από έξι χώρες ολοκλήρωσαν δεκαήμερη άσκηση έρευνας και διάσωσης και προστασίας θαλάσσιων οδών.",
  importance: "medium",
  independent: 3,
  sources: [
    src("Defense News", "Multinational naval drill wraps up in the Mediterranean", "10:00", "exercise"),
    src("ΕΡΤ News", "Ολοκληρώθηκε η άσκηση με συμμετοχή του Πολεμικού Ναυτικού", "10:30", "exercise"),
    src("Πρώτο Θέμα", "Τα συμπεράσματα της άσκησης", "11:00", null),
  ],
  devs: [
    ["fact", "Ολοκληρώθηκε η δεκαήμερη άσκηση με συμμετοχή έξι χωρών.", [0, 1]],
    ["commentary", "Αναλυτής τη χαρακτηρίζει «ποιοτικό άλμα» στη διαλειτουργικότητα.", [2]],
  ],
  analysis: "Η άσκηση επαναλαμβάνεται κάθε χρόνο με αυξανόμενη συμμετοχή.",
  assessment: "Ενίσχυση της συνεργασίας στην Ανατολική Μεσόγειο το 2027.",
});

const ai = event({
  title: "Νέο data center στην Αττική με επένδυση 500 εκατ.",
  summary: "Διεθνής πάροχος cloud ανακοίνωσε δεύτερο κέντρο δεδομένων στην Αττική, με λειτουργία από το 2028.",
  importance: "low",
  independent: 2,
  sources: [
    src("Ναυτεμπορική", "Επένδυση 500 εκατ. σε νέο data center", "14:00", "datacenter"),
    src("Ars Technica", "New cloud region planned for Athens", "14:30", "datacenter"),
  ],
  devs: [["fact", "Ανακοινώθηκε επένδυση 500 εκατ. ευρώ.", [0, 1]]],
  analysis: "Τρίτη τέτοια ανακοίνωση μέσα στο 2026.",
  assessment: "Η ενεργειακή επάρκεια θα είναι κρίσιμη.",
});

const sections = [
  { topic_id: "general", topic_name: "Γενικά", events: [digitalCard, summit, storm, ecb, port] },
  { topic_id: "greek-turkish", topic_name: "Ελληνοτουρκικά", events: [navtex, contacts] },
  { topic_id: "energy", topic_name: "Ενέργεια", events: [lng, wind] },
  { topic_id: "defence", topic_name: "Άμυνα και Ασφάλεια", events: [exercise] },
  { topic_id: "tech-ai", topic_name: "Τεχνολογία και AI", events: [ai] },
];

export const briefing = {
  id: "sample-20261217",
  title: "Ενημέρωση 17/12/2026 08:00",
  type: "scheduled",
  period_from: "2026-12-16T06:00:00Z",
  period_to: "2026-12-17T06:00:00Z",
  created_at: "2026-12-17T06:00:00Z",
  llm_model: "claude-sonnet-5-5",
  embedding_model: "intfloat/multilingual-e5-small",
  sections,
  stats: { articles_count: 64, events_count: 12, sources_count: 11 },
  errors: [],
};

const cover = (ev, topic_name, img) => ({
  title: ev.synthesis.title,
  topic_name,
  importance: ev.synthesis.importance,
  image_url: img ? photo(img) : ev.image?.image_url ?? null,
});

export const briefings = [
  { id: briefing.id, title: briefing.title, created_at: briefing.created_at, stats: briefing.stats, type: "scheduled", cover: cover(summit, "Γενικά") },
  { id: "s2", title: "Ενημέρωση 16/12/2026 18:00", created_at: "2026-12-16T16:00:00Z", stats: { articles_count: 51, events_count: 10, sources_count: 10 }, type: "scheduled", cover: cover(ecb, "Οικονομία", "ecb") },
  { id: "s3", title: "Ενημέρωση 16/12/2026 08:00", created_at: "2026-12-16T06:00:00Z", stats: { articles_count: 47, events_count: 9, sources_count: 11 }, type: "scheduled", cover: cover(storm, "Ελλάδα", "storm") },
  { id: "s4", title: "Ενημέρωση 15/12/2026 18:00", created_at: "2026-12-15T16:00:00Z", stats: { articles_count: 44, events_count: 8, sources_count: 9 }, type: "manual", cover: cover(lng, "Ενέργεια", "lng") },
];

const update = (source_name, title, time, img, seen) => ({
  ...src(source_name, title, time, img),
  similarity: 0.91,
  found_at: at(time),
  seen,
  notified: true,
});

export const follows = [
  {
    id: "f1",
    event_key: navtex.synthesis.source_article_ids.join(","),
    title: navtex.synthesis.title,
    summary: navtex.synthesis.summary,
    topic_id: "greek-turkish",
    briefing_id: briefing.id,
    image_url: navtex.image.image_url,
    created_at: "2026-12-17T06:00:00Z",
    last_checked_at: "2026-12-17T10:30:00Z",
    updates: [
      update("Καθημερινή", "Επικοινωνία των ΥΠΕΞ μετά τη NAVTEX", "09:40", "aegean", true),
      update("ΕΡΤ News", "Σε επιφυλακή το ΠΝ στο κεντρικό Αιγαίο", "11:20", "navy", false),
      update("Defense News", "Greek navy shadows Turkish survey area", "12:05", "navy", false),
    ],
    unseen: 2,
  },
  {
    id: "f2",
    event_key: summit.synthesis.source_article_ids.join(","),
    title: summit.synthesis.title,
    summary: summit.synthesis.summary,
    topic_id: "eu",
    briefing_id: briefing.id,
    image_url: summit.image.image_url,
    created_at: "2026-12-17T06:00:00Z",
    last_checked_at: "2026-12-17T10:30:00Z",
    updates: [update("Politico Europe", "Defence fund: how the money will be split", "10:10", "brussels", true)],
    unseen: 0,
  },
];

export const preferences = {
  topic_ids: ["general", "greek-turkish", "energy", "defence", "tech-ai", "economy", "eu"],
  email: {
    enabled: true,
    recipients: ["reader@example.com"],
    topic_ids: null,
    times: ["08:00", "18:00"],
    hours: 12,
    only_if_high: false,
    follow_alerts: true,
  },
  push: { follow_alerts: true, briefings: true },
};

export const me = {
  auth_enabled: true,
  user: { id: "u1", email: "reader@example.com", created_at: "2026-12-01T09:00:00Z", totp_enabled: true, recovery_codes_left: 8 },
};

export const config = {
  auth_enabled: true,
  llm_model: "claude-sonnet-5-5",
  social_sharing_enabled: true,
  email_configured: true,
  scheduler_enabled: true,
  push_configured: true,
  timezone: "Europe/Athens",
};

export const topics = catalog.topics;
export const sources = catalog.sources;
