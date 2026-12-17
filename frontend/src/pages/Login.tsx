import { useState } from "react";
import { useNavigate } from "react-router";
import { api } from "../api/client";
import Logo from "../components/Logo";
import { useAuth } from "../lib/auth";

const EMAIL_RE = /^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$/;

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh items-center justify-center px-4">
      <div className="nima-backdrop" aria-hidden />
      <div className="card rise flex w-full max-w-[420px] flex-col gap-6 p-8 max-sm:p-6">
        <Logo variant="full" />
        {children}
      </div>
    </div>
  );
}

const input = "h-11 rounded-lg border border-line-strong bg-bg px-3 text-ink focus:border-accent";

export function Login() {
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle");
  const [err, setErr] = useState<string>();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!EMAIL_RE.test(email.trim())) return setErr("Γράψε ένα έγκυρο email.");
    setErr(undefined);
    setState("sending");
    try {
      await api.login(email.trim());
      setState("sent");
    } catch (x) {
      setErr((x as Error).message);
      setState("idle");
    }
  };

  if (state === "sent") {
    return (
      <Shell>
        <div className="fade-in flex flex-col gap-2 text-center">
          <h1 className="m-0 text-xl font-bold text-ink-strong">Έλεγξε το email σου</h1>
          <p className="m-0 text-sm text-ink-soft">
            Αν το <strong>{email.trim()}</strong> μπορεί να συνδεθεί, θα λάβεις σύνδεσμο που ισχύει 15 λεπτά.
          </p>
          <button className="btn-secondary mt-2 h-10 self-center" onClick={() => setState("idle")}>Άλλο email</button>
        </div>
      </Shell>
    );
  }

  return (
    <Shell>
      <form onSubmit={submit} className="flex flex-col gap-3">
        <label htmlFor="login-email" className="tech-label">Σύνδεση με email</label>
        <input id="login-email" type="email" autoComplete="email" autoFocus value={email}
          onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" className={input} />
        <button className="btn-primary h-11" disabled={state === "sending" || !email.trim()}>
          {state === "sending" ? "Αποστολή…" : "Στείλε μου σύνδεσμο"}
        </button>
        {err && <p role="alert" className="fade-in m-0 text-sm text-high">{err}</p>}
        <p className="m-0 text-xs text-ink-muted">
          Χωρίς κωδικό. Κρατάμε μόνο το email σου. Μπορείς να διαγράψεις τον λογαριασμό όποτε θέλεις.
        </p>
      </form>
    </Shell>
  );
}

export function LoginVerify() {
  const navigate = useNavigate();
  const { reload } = useAuth();
  // Read once and drop the token from the address bar and history
  const [token] = useState(() => {
    const t = new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "";
    if (t) window.history.replaceState(null, "", window.location.pathname);
    return t;
  });
  const [step, setStep] = useState<"link" | "mfa">("link");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();

  const done = async () => { await reload(); navigate("/", { replace: true }); };

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErr(undefined);
    try { await fn(); } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  };

  // A click, not an automatic POST on load: mail scanners that open links must not use up the token
  const confirm = () => run(async () => {
    const r = await api.verify(token);
    if (r.mfa_required) setStep("mfa"); else await done();
  });
  const sendCode = (e: React.FormEvent) => { e.preventDefault(); void run(async () => { await api.mfa(code.trim()); await done(); }); };

  if (!token) {
    return (
      <Shell>
        <p className="m-0 text-center text-ink-soft">Ο σύνδεσμος δεν είναι πλήρης. Ζήτησε νέο από τη σελίδα σύνδεσης.</p>
        <a href="/" className="btn-secondary h-10 self-center">Σύνδεση</a>
      </Shell>
    );
  }

  return (
    <Shell>
      {step === "link" ? (
        <div className="flex flex-col gap-3">
          <button className="btn-primary h-11" onClick={confirm} disabled={busy} autoFocus>
            {busy ? "Σύνδεση…" : "Σύνδεση στο Nima"}
          </button>
        </div>
      ) : (
        <form onSubmit={sendCode} className="fade-in flex flex-col gap-3">
          <label htmlFor="mfa-code" className="tech-label">Κωδικός από την εφαρμογή επαλήθευσης</label>
          <input id="mfa-code" inputMode="numeric" autoComplete="one-time-code" autoFocus value={code}
            onChange={(e) => setCode(e.target.value)} placeholder="123456" maxLength={20}
            className={`${input} text-center font-mono text-lg tracking-[.3em]`} />
          <button className="btn-primary h-11" disabled={busy || code.trim().length < 6}>{busy ? "Έλεγχος…" : "Συνέχεια"}</button>
          <p className="m-0 text-xs text-ink-muted">Δεν έχεις το κινητό σου; Γράψε έναν από τους κωδικούς ανάκτησης.</p>
        </form>
      )}
      {err && (
        <div role="alert" className="fade-in flex flex-col gap-2 text-center text-sm text-high">
          {err}
          <a href="/" className="text-xs">Νέος σύνδεσμος</a>
        </div>
      )}
    </Shell>
  );
}
