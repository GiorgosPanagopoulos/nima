import { useState } from "react";
import { api } from "../api/client";
import type { TotpSetup } from "../api/types";
import { ErrorBox } from "../components/Status";
import { useAuth } from "../lib/auth";
import { Icon } from "../lib/icons";
import Page, { Title } from "./Page";

const input = "h-10 rounded-lg border border-line-strong bg-bg px-3 text-sm text-ink focus:border-accent";

function download(name: string, text: string, type = "text/plain") {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  URL.revokeObjectURL(url);
}

function CodeInput({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) {
  return (
    <input aria-label={label} inputMode="numeric" autoComplete="one-time-code" value={value} maxLength={20}
      onChange={(e) => onChange(e.target.value)} placeholder="123456"
      className={`${input} w-[160px] text-center font-mono tracking-[.2em]`} />
  );
}

function RecoveryCodes({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  return (
    <div className="fade-in flex flex-col gap-3 rounded-lg border border-warn-line bg-warn-bg p-4">
      <p className="m-0 text-sm text-warn">
        Κωδικοί ανάκτησης. Φύλαξέ τους τώρα: δεν θα εμφανιστούν ξανά. Ο καθένας ισχύει μία φορά, αν χάσεις το κινητό.
      </p>
      <ul className="m-0 grid list-none grid-cols-2 gap-2 p-0 font-mono text-sm text-ink-strong sm:grid-cols-5">
        {codes.map((c) => <li key={c}>{c}</li>)}
      </ul>
      <div className="flex flex-wrap gap-2">
        <button className="btn-secondary h-9" onClick={() => void navigator.clipboard?.writeText(codes.join("\n"))}>Αντιγραφή</button>
        <button className="btn-secondary h-9" onClick={() => download("nima-recovery-codes.txt", codes.join("\n") + "\n")}>Λήψη .txt</button>
        <button className="btn-primary h-9" onClick={onDone}>Τους φύλαξα</button>
      </div>
    </div>
  );
}

function TwoFactor() {
  const { user, reload } = useAuth();
  const [setup, setSetup] = useState<TotpSetup>();
  const [code, setCode] = useState("");
  const [codes, setCodes] = useState<string[]>();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<Error>();
  if (!user) return null;

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErr(undefined);
    try { await fn(); setCode(""); } catch (x) { setErr(x as Error); } finally { setBusy(false); }
  };

  return (
    <section className="card rise flex flex-col gap-4 p-6" style={{ "--i": 1 } as React.CSSProperties}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex flex-col gap-0.5">
          <span className="flex items-center gap-2 text-[15px] font-semibold text-ink-strong">
            <Icon name="lock" className="size-4 text-accent" /> Επαλήθευση σε δύο βήματα
          </span>
          <span className="text-[13px] text-ink-muted">
            Μετά τον σύνδεσμο στο email, ζητά και κωδικό από Google Authenticator ή άλλη εφαρμογή TOTP.
          </span>
        </div>
        <span className={`shrink-0 rounded-full px-2.5 py-0.5 font-mono text-xs ${user.totp_enabled ? "bg-fact-bg text-fact" : "bg-chip text-ink-muted"}`}>
          {user.totp_enabled ? "ενεργή" : "ανενεργή"}
        </span>
      </div>

      {codes && <RecoveryCodes codes={codes} onDone={() => setCodes(undefined)} />}

      {!user.totp_enabled && !setup && (
        <button className="btn-primary h-10 self-start" disabled={busy} onClick={() => run(async () => setSetup(await api.totpSetup()))}>
          Ενεργοποίηση
        </button>
      )}

      {!user.totp_enabled && setup && (
        <div className="fade-in flex flex-wrap items-start gap-6">
          <img src={setup.qr_data_uri} alt="QR για την εφαρμογή επαλήθευσης"
            className="size-[200px] rounded-lg bg-white p-1" />
          <form className="flex min-w-[240px] flex-1 flex-col gap-3"
            onSubmit={(e) => { e.preventDefault(); void run(async () => { setCodes((await api.totpEnable(code.trim())).recovery_codes); setSetup(undefined); await reload(); }); }}>
            <ol className="m-0 flex flex-col gap-1 pl-5 text-sm text-ink-soft">
              <li>Άνοιξε το Google Authenticator και σκάναρε το QR.</li>
              <li>Γράψε τον 6ψήφιο κωδικό που εμφανίζεται.</li>
            </ol>
            <details className="text-xs text-ink-muted">
              <summary className="cursor-pointer">Δεν σκανάρεται; Γράψε το κλειδί χειροκίνητα</summary>
              <code className="mt-1 block font-mono break-all text-ink-strong">{setup.secret}</code>
            </details>
            <div className="flex flex-wrap gap-2">
              <CodeInput value={code} onChange={setCode} label="Κωδικός επαλήθευσης" />
              <button className="btn-primary h-10" disabled={busy || code.trim().length < 6}>Επιβεβαίωση</button>
              <button type="button" className="btn-secondary h-10" onClick={() => setSetup(undefined)}>Άκυρο</button>
            </div>
          </form>
        </div>
      )}

      {user.totp_enabled && !codes && (
        <div className="flex flex-col gap-2">
          <span className="text-sm text-ink-soft">
            Κωδικοί ανάκτησης που απομένουν: <strong className="font-mono">{user.recovery_codes_left}</strong>.
            Για αλλαγές γράψε έναν τρέχοντα κωδικό.
          </span>
          <div className="flex flex-wrap gap-2">
            <CodeInput value={code} onChange={setCode} label="Τρέχων κωδικός" />
            <button className="btn-secondary h-10" disabled={busy || code.trim().length < 6}
              onClick={() => run(async () => { setCodes((await api.recoveryCodes(code.trim())).recovery_codes); await reload(); })}>
              Νέοι κωδικοί ανάκτησης
            </button>
            <button className="btn-secondary h-10 text-high" disabled={busy || code.trim().length < 6}
              onClick={() => run(async () => { await api.totpDisable(code.trim()); await reload(); })}>
              Απενεργοποίηση
            </button>
          </div>
        </div>
      )}
      {err && <ErrorBox error={err} />}
    </section>
  );
}

function Privacy() {
  const { user, logout } = useAuth();
  const [confirm, setConfirm] = useState("");
  const [code, setCode] = useState("");
  const [err, setErr] = useState<Error>();
  const [busy, setBusy] = useState(false);
  if (!user) return null;

  const exportData = async () => {
    try { download("nima-data.json", JSON.stringify(await api.exportData(), null, 2), "application/json"); }
    catch (x) { setErr(x as Error); }
  };
  const remove = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try { await api.deleteAccount(confirm, code.trim()); await logout(); }
    catch (x) { setErr(x as Error); setBusy(false); }
  };

  return (
    <section className="card rise flex flex-col gap-4 p-6" style={{ "--i": 2 } as React.CSSProperties}>
      <div className="flex flex-col gap-0.5">
        <span className="text-[15px] font-semibold text-ink-strong">Τα δεδομένα σου</span>
        <span className="text-[13px] text-ink-muted">
          Κρατάμε μόνο το email σου, τις ρυθμίσεις, τις ειδήσεις που παρακολουθείς και τις συσκευές για ειδοποιήσεις.
        </span>
      </div>
      <button className="btn-secondary h-10 self-start" onClick={exportData}>Λήψη των δεδομένων μου (JSON)</button>
      <form onSubmit={remove} className="flex flex-col gap-2 rounded-lg border border-high/40 p-4">
        <span className="text-sm font-semibold text-high">Διαγραφή λογαριασμού</span>
        <span className="text-[13px] text-ink-muted">Οριστική. Διαγράφονται λογαριασμός, ρυθμίσεις, παρακολουθήσεις και συσκευές.</span>
        <div className="flex flex-wrap gap-2">
          <input aria-label="Email για επιβεβαίωση" value={confirm} onChange={(e) => setConfirm(e.target.value)}
            placeholder={user.email} className={`${input} min-w-[220px] flex-1`} />
          {user.totp_enabled && <CodeInput value={code} onChange={setCode} label="Κωδικός επαλήθευσης" />}
          <button className="btn-secondary h-10 text-high" disabled={busy || confirm.trim().toLowerCase() !== user.email}>Διαγραφή</button>
        </div>
      </form>
      {err && <ErrorBox error={err} />}
    </section>
  );
}

export default function Account() {
  const { enabled, user, logout } = useAuth();
  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tech-label">Σύνδεση και ασφάλεια</div>
          <Title>Λογαριασμός</Title>
        </div>
        {user && <button className="btn-secondary h-10" onClick={logout}>Αποσύνδεση</button>}
      </header>
      {!enabled && (
        <div className="card px-6 py-8 text-ink-soft">
          Οι λογαριασμοί είναι κλειστοί (τοπική χρήση). Ενεργοποιούνται με <code>AUTH_ENABLED</code> ή αυτόματα όταν το
          <code> PUBLIC_URL</code> δεν είναι localhost.
        </div>
      )}
      {user && (
        <>
          <section className="card rise flex items-center gap-3 p-6" style={{ "--i": 0 } as React.CSSProperties}>
            <span className="flex size-10 items-center justify-center rounded-full bg-accent/15 text-accent"><Icon name="user" /></span>
            <div className="flex flex-col">
              <span className="font-semibold text-ink-strong">{user.email}</span>
              <span className="text-xs text-ink-muted">Σύνδεση με σύνδεσμο στο email</span>
            </div>
          </section>
          <TwoFactor />
          <Privacy />
        </>
      )}
    </Page>
  );
}
