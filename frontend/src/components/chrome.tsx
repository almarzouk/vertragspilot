"use client";

import { FileSearch, Languages } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import type { ReactNode } from "react";

export const DEMO = process.env.NEXT_PUBLIC_DEMO_MODE === "true";

export function DemoBanner() {
  const t = useTranslations("chrome");
  if (!DEMO) return null;
  return (
    <div className="bg-amber-100 px-4 py-1.5 text-center text-xs font-medium text-amber-950 print:hidden" role="note">
      {t("demoBanner")}
    </div>
  );
}

export function LocaleSwitcher({ className }: { className?: string }) {
  const locale = useLocale();
  const router = useRouter();
  const t = useTranslations("chrome");
  const next = locale === "de" ? "en" : "de";
  return (
    <button
      type="button"
      onClick={() => {
        document.cookie = `locale=${next}; path=/; max-age=31536000; samesite=lax`;
        // Logged-in users keep the choice in their profile (ignored for demo accounts).
        fetch("/api/v1/auth/me/locale", {
          method: "PATCH",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ locale: next }),
        }).catch(() => undefined);
        router.refresh();
      }}
      className={className ?? "inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-sm text-muted hover:bg-white hover:text-ink"}
      title={t("switchLanguage")}
      lang={next}
    >
      <Languages className="size-4" aria-hidden />
      {next === "en" ? "English" : "Deutsch"}
      <span className="sr-only" lang={locale}>
        {" "}
        ({t("switchLanguage")})
      </span>
    </button>
  );
}

export function Logo({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="inline-flex items-center gap-2 font-semibold tracking-tight text-ink">
      <span className="grid size-8 place-items-center rounded-lg bg-brand-600 text-white">
        <FileSearch className="size-5" aria-hidden />
      </span>
      VertragsPilot
    </Link>
  );
}

export function SiteFooter() {
  const t = useTranslations("chrome");
  return (
    <footer className="mt-16 border-t border-line bg-white print:hidden">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-6 text-sm text-muted">
        <p>© 2026 VertragsPilot · {t("footerNote")}</p>
        <nav aria-label={t("legalNav")} className="flex flex-wrap gap-4">
          <Link href="/impressum" className="hover:text-ink">{t("imprint")}</Link>
          <Link href="/datenschutz" className="hover:text-ink">{t("privacy")}</Link>
          <Link href="/barrierefreiheit" className="hover:text-ink">{t("accessibility")}</Link>
          <LocaleSwitcher />
        </nav>
      </div>
    </footer>
  );
}

export function PublicShell({ children, right }: { children: ReactNode; right?: ReactNode }) {
  const t = useTranslations("chrome");
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
          <Logo />
          <div className="flex items-center gap-3">
            {right ?? (
              <Link href="/login" className="text-sm font-medium text-brand-700 hover:underline">
                {t("staffLogin")}
              </Link>
            )}
          </div>
        </div>
      </header>
      <main id="main" className="flex-1">{children}</main>
      <SiteFooter />
    </div>
  );
}
