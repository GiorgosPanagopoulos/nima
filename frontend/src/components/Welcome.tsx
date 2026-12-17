import { useState } from "react";
import { Link } from "react-router";
import { Icon } from "../lib/icons";

const KEY = "nima.welcomed";
const STEPS = [
  { to: "/settings/topics", icon: "topics", title: "Διάλεξε θεματικές", text: "Γενικά, Ελλάδα, Οικονομία, Άμυνα, Αθλητικά και άλλα." },
  { to: "/new", icon: "new", title: "Φτιάξε briefing", text: "Το Nima διαβάζει τις πηγές και γράφει σύνοψη με links." },
  { to: "/settings/notifications", icon: "bell", title: "Λάβε το στο email", text: "Κάθε πρωί ή όποτε θέλεις, και για ειδήσεις που παρακολουθείς." },
];

export default function Welcome() {
  const [show, setShow] = useState(() => !localStorage.getItem(KEY));
  if (!show) return null;
  const close = () => { localStorage.setItem(KEY, "1"); setShow(false); };

  return (
    <section className="card rise relative overflow-hidden p-6 max-sm:p-4" aria-labelledby="welcome-title">
      <div className="pointer-events-none absolute -top-24 -right-24 size-64 rounded-full bg-accent/15 blur-3xl" aria-hidden />
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 id="welcome-title" className="m-0 text-xl font-semibold text-ink-strong">Καλώς ήρθες στο Nima</h2>
          <p className="mb-0 mt-1 text-ink-soft">Οι ειδήσεις της ημέρας, ανά θεματική, με πηγές. Τρία βήματα για να ξεκινήσεις:</p>
        </div>
        <button onClick={close} className="flex size-11 shrink-0 items-center justify-center rounded-lg text-xl text-ink-muted hover:bg-ink/5 hover:text-ink" aria-label="Κλείσιμο">×</button>
      </div>
      <ol className="m-0 mt-5 grid list-none gap-3 p-0 sm:grid-cols-3">
        {STEPS.map((s, i) => (
          <li key={s.to} className="rise" style={{ "--i": i + 1 } as React.CSSProperties}>
            <Link to={s.to} onClick={i === STEPS.length - 1 ? close : undefined}
              className="group flex h-full flex-col gap-2 rounded-xl border border-line bg-inset/70 p-4 transition-all hover:-translate-y-0.5 hover:border-accent/60 hover:no-underline">
              <span className="flex items-center gap-3">
                <span className="flex size-9 items-center justify-center rounded-full bg-accent font-mono text-sm font-bold text-bg">{i + 1}</span>
                <Icon name={s.icon} className="size-5 text-accent" />
              </span>
              <span className="font-semibold text-ink-strong">{s.title}</span>
              <span className="text-sm text-ink-muted">{s.text}</span>
            </Link>
          </li>
        ))}
      </ol>
    </section>
  );
}
