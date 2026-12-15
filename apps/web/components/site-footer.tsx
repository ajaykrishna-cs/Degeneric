import Link from "next/link";

const PROFILE_URL = "https://github.com/ajaykrishna-cs";

const linkClass = "transition-colors hover:text-ink";

/** Quiet attribution and legal footer, shared by every page. */
export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-line">
      <div className="mx-auto flex w-full max-w-[1180px] flex-col gap-3 px-6 py-6 text-xs text-muted sm:flex-row sm:items-center sm:justify-between md:px-10">
        <p>
          © 2026 Degeneric · Created by <span className="text-ink-soft">Ajay Krishna</span>
        </p>
        <nav
          aria-label="Creator, about and legal"
          className="flex flex-wrap items-center gap-x-5 gap-y-2"
        >
          <a
            href={PROFILE_URL}
            target="_blank"
            rel="noreferrer noopener"
            className={linkClass}
          >
            GitHub profile
          </a>
          <Link href="/about" className={linkClass}>
            About
          </Link>
          <Link href="/privacy" className={linkClass}>
            Privacy Policy
          </Link>
          <Link href="/terms" className={linkClass}>
            Terms of Use
          </Link>
        </nav>
      </div>
    </footer>
  );
}
