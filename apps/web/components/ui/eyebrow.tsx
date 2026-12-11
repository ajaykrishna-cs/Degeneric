import { cn } from "@/lib/utils";

/** Small monospaced label used above sections and fields. */
function Eyebrow({
  children,
  className,
  tone = "muted",
}: {
  children: React.ReactNode;
  className?: string;
  tone?: "muted" | "accent" | "ink";
}) {
  return (
    <p
      className={cn(
        "font-mono text-[0.65rem] uppercase tracking-[0.22em]",
        tone === "muted" && "text-muted",
        tone === "accent" && "text-accent",
        tone === "ink" && "text-ink",
        className,
      )}
    >
      {children}
    </p>
  );
}

export { Eyebrow };
