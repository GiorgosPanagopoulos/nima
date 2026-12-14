export default function Page({ children, wide }: { children: React.ReactNode; wide?: boolean }) {
  return <div className={`mx-auto flex flex-col gap-6 ${wide ? "max-w-[1080px]" : "max-w-[1040px]"}`}>{children}</div>;
}

export function Title({ children }: { children: React.ReactNode }) {
  return <h1 className="m-0 text-[32px] font-bold text-ink-strong">{children}</h1>;
}
