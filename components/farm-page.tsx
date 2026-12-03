"use client";
import { UiText, useT } from "@/components/language-provider";
import Link from "next/link";
import { BrandLogo } from "@/components/brand-logo";
import { Reveal, ScrollProgress } from "@/components/page-motion";

export function FarmPageHeader({ children }: { children?: React.ReactNode }) {
  const uiText = useT();
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-canvas text-farm-950">
      <div className="mx-auto flex min-h-16 max-w-[1500px] flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2 sm:px-8">
        <Link href="/" aria-label={uiText("FarmChain · trang chính")} className="action-motion inline-flex">
          <BrandLogo />
        </Link>
        {children}
      </div>
      <ScrollProgress />
    </header>
  );
}

export function FarmPageFooter({ children, animateWordmark = true }: { children?: React.ReactNode; animateWordmark?: boolean }) {
  const uiText = useT();
  return (
    <footer className="farm-footer overflow-hidden rounded-2xl border border-farm-200 bg-farm-100 px-5 pt-5 text-farm-950 sm:px-8 sm:pt-7">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-farm-200 pb-4">
        <Link href="/" aria-label={uiText("FarmChain · trang chính")} className="action-motion inline-flex">
          <BrandLogo />
        </Link>
        <nav aria-label={uiText("Liên kết chân trang")} className="flex flex-wrap gap-x-4 gap-y-2 text-sm font-semibold text-farm-900">
          <Link href="/trace" className="hover:underline"><UiText text={"Tra cứu lô"}/></Link>
        </nav>
        {children}
      </div>
      {animateWordmark ? (
        <Reveal><div data-reveal aria-hidden="true" className="farm-footer-wordmark">FarmChain</div></Reveal>
      ) : (
        <div aria-hidden="true" className="farm-footer-wordmark">FarmChain</div>
      )}
    </footer>
  );
}
