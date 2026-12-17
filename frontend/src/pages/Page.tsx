import { createContext, useContext } from "react";

// Set by Settings when a page is rendered as a tab, so it drops its own frame and h1.
export const EmbeddedContext = createContext(false);

export default function Page({ children, wide }: { children: React.ReactNode; wide?: boolean }) {
  const embedded = useContext(EmbeddedContext);
  if (embedded) return <div className="flex flex-col gap-6">{children}</div>;
  return <div className={`mx-auto flex flex-col gap-6 ${wide ? "max-w-[1080px]" : "max-w-[1040px]"}`}>{children}</div>;
}

export function Title({ children }: { children: React.ReactNode }) {
  const embedded = useContext(EmbeddedContext);
  // The active tab already shows the name.
  if (embedded) return <h2 className="sr-only">{children}</h2>;
  return <h1 className="m-0 text-[32px] font-bold text-ink-strong">{children}</h1>;
}
