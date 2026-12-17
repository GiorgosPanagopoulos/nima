import { Link } from "react-router";

// AI Act Art. 50: visible disclosure on every AI-generated output. Text mirrors app/compliance.py AI_NOTICE.
export default function AiNotice({ model, compact }: { model?: string; compact?: boolean }) {
  if (compact) {
    return (
      <p className="m-0 text-xs text-ink-muted" role="note">
        Κείμενα που δημιουργήθηκαν από ΤΝ{model ? ` (${model})` : ""}. Ελέγξτε τα πριν τα δημοσιεύσετε· η ετικέτα «[Σύνοψη με ΤΝ]» πρέπει να μείνει.
      </p>
    );
  }
  return (
    <aside role="note" aria-label="Περιεχόμενο τεχνητής νοημοσύνης" className="rounded-lg border-l-4 border-accent bg-inset px-4 py-3 text-sm text-ink-soft">
      <strong className="text-ink-strong">Περιεχόμενο τεχνητής νοημοσύνης.</strong> Το κείμενο δημιουργήθηκε αυτόματα από
      σύστημα ΤΝ{model ? ` (${model})` : ""} με βάση τα άρθρα των πηγών που αναφέρονται. Μπορεί να περιέχει λάθη ή
      παραλείψεις: ελέγξτε τα πρωτότυπα άρθρα πριν βασιστείτε σε αυτό. Οι εκτιμήσεις είναι του μοντέλου, όχι των πηγών.{" "}
      <Link to="/ai">Περισσότερα</Link>
    </aside>
  );
}
