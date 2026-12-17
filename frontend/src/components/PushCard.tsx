import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Preferences, PushPrefs } from "../api/types";
import { disablePush, enablePush, isIos, isStandalone, pushState, type PushState } from "../lib/push";
import { DEV } from "../lib/config";
import { Toggle } from "./Status";

const HINT: Record<PushState, string> = {
  on: "Ενεργές σε αυτή τη συσκευή.",
  off: "Ανενεργές σε αυτή τη συσκευή.",
  denied: "Τις έχεις μπλοκάρει. Επίτρεψέ τες από τις ρυθμίσεις του browser για το Nima.",
  unsupported: "Ο browser δεν υποστηρίζει ειδοποιήσεις.",
  insecure: "Χρειάζεται HTTPS (ή localhost).",
};

/** Web Push on this device + which events trigger a push. */
export default function PushCard({ prefs, configured, update }: {
  prefs: Preferences; configured: boolean; update: (fn: (p: Preferences) => Preferences) => void;
}) {
  const [state, setState] = useState<PushState>();
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string>();

  useEffect(() => { pushState().then(setState).catch(() => setState("unsupported")); }, []);
  const set = (patch: Partial<PushPrefs>) => update((p) => ({ ...p, push: { ...p.push, ...patch } }));
  const iosNeedsInstall = isIos() && !isStandalone();
  // Per-event toggles only mean something once push works on this device.
  const active = configured && state === "on";

  const toggle = async (on: boolean) => {
    setBusy(true);
    setMsg(undefined);
    try { setState(await (on ? enablePush() : disablePush())); }
    catch (e) { setMsg((e as Error).message); }
    finally { setBusy(false); }
  };
  const test = async () => {
    setMsg(undefined);
    try { const r = await api.pushTest(); setMsg(r.sent ? "Στάλθηκε. Κοίτα τις ειδοποιήσεις σου." : "Καμία συσκευή δεν δέχτηκε την ειδοποίηση."); }
    catch (e) { setMsg((e as Error).message); }
  };

  return (
    <section className="card rise flex flex-col gap-4 p-6 max-sm:p-4" style={{ "--i": 1 } as React.CSSProperties}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex flex-col gap-0.5">
          <span className="text-[15px] font-semibold text-ink-strong">Ειδοποιήσεις στο κινητό και στον υπολογιστή</span>
          <span className="text-[13px] text-ink-muted">{state ? HINT[state] : "Έλεγχος…"}</span>
        </div>
        <Toggle
          checked={state === "on"}
          onChange={toggle}
          label="Ειδοποιήσεις σε αυτή τη συσκευή"
          disabled={!configured || busy || !state || ["unsupported", "insecure", "denied"].includes(state) || iosNeedsInstall}
        />
      </div>

      {!configured && (
        <div className="rounded-lg border border-warn-line bg-warn-bg px-4 py-3 text-sm text-warn">
          Οι ειδοποιήσεις δεν έχουν ενεργοποιηθεί στον server.
          {DEV && <> Τρέξε <code>python -m app.cli vapid-keys</code> και βάλε τα κλειδιά στο <code>.env</code>.</>}
        </div>
      )}
      {configured && iosNeedsInstall && (
        <div className="rounded-lg border border-line bg-inset px-4 py-3 text-sm text-ink-soft">
          Στο iPhone οι ειδοποιήσεις δουλεύουν όταν το Nima είναι εγκατεστημένο: Safari → Κοινοποίηση → «Προσθήκη στην οθόνη Αφετηρίας», και άνοιξέ το από εκεί.
        </div>
      )}

      <div className={`flex flex-col gap-3 border-t border-line pt-4 ${active ? "" : "opacity-60"}`}>
        <Line title="Νέες εξελίξεις σε ειδήσεις που παρακολουθώ">
          <Toggle checked={active && prefs.push.follow_alerts} onChange={(v) => set({ follow_alerts: v })} label="Push για παρακολουθούμενες ειδήσεις" disabled={!active} />
        </Line>
        <Line title="Όταν είναι έτοιμο το προγραμματισμένο briefing">
          <Toggle checked={active && prefs.push.briefings} onChange={(v) => set({ briefings: v })} label="Push για προγραμματισμένα briefings" disabled={!active} />
        </Line>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button className="btn-secondary" onClick={test} disabled={state !== "on"}>Δοκιμαστική ειδοποίηση</button>
        {msg && <span className="fade-in text-sm text-ink-soft">{msg}</span>}
      </div>
    </section>
  );
}

function Line({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-sm text-ink">{title}</span>
      {children}
    </div>
  );
}
