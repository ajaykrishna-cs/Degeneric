import Link from "next/link";

/** Shared shell for the About and legal pages. Keeps the home page untouched. */
export function ContentPage({
  title,
  lede,
  children,
}: {
  title: string;
  lede: string;
  children: React.ReactNode;
}) {
  return (
    <div className="mx-auto flex w-full max-w-[1180px] flex-1 flex-col px-6 md:px-10">
      <header className="flex items-center justify-between gap-4 py-6">
        <Link
          href="/"
          className="font-mono text-xs uppercase tracking-[0.32em] text-ink"
        >
          Degeneric
        </Link>
        <Link
          href="/"
          className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted transition-colors hover:text-ink"
        >
          Back to analysis
        </Link>
      </header>

      <div className="h-px w-full bg-line" aria-hidden="true" />

      <main className="max-w-3xl pb-8 pt-14 md:pt-20">
        <h1 className="font-serif text-[clamp(2.4rem,5vw,3.6rem)] leading-[1.02] tracking-[-0.01em] text-ink">
          {title}
        </h1>
        <p className="mt-6 text-lg leading-relaxed text-ink-soft">{lede}</p>
        <div className="mt-10 text-[0.95rem] leading-relaxed text-ink-soft">{children}</div>
      </main>
    </div>
  );
}

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-10 border-t border-line pt-6">
      <h2 className="font-serif text-2xl leading-snug text-ink">{title}</h2>
      <div className="mt-3 space-y-3">{children}</div>
    </section>
  );
}

/** Marks a detail the repository cannot verify and an operator must confirm. */
export function ToConfirm({ children }: { children: React.ReactNode }) {
  return (
    <p className="border-l-2 border-accent/60 pl-3 text-[0.8rem] leading-relaxed text-muted">
      <span className="font-mono text-[0.7rem] uppercase tracking-[0.16em]">To confirm:</span>{" "}
      {children}
    </p>
  );
}
