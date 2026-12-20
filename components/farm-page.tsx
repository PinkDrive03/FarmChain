"use client";
import { useT } from "@/components/language-provider";
import Link from "next/link";
import { BrandLogo } from "@/components/brand-logo";
import { FarmFooter } from "@/components/farm-footer";
import { ScrollProgress } from "@/components/page-motion";

export function FarmPageHeader({ children }: { children?: React.ReactNode }) {
  const uiText = useT();
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-canvas text-farm-950">
      <div className="mx-auto flex min-h-16 max-w-[1500px] flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2 sm:px-8">
        <Link href="/" data-farm-brand aria-label={uiText("FarmChain · trang chính")} className="action-motion inline-flex">
          <BrandLogo />
        </Link>
        {children}
      </div>
      <ScrollProgress />
    </header>
  );
}

export function FarmPageFooter({ children }: { children?: React.ReactNode; animateWordmark?: boolean }) {
  return <FarmFooter>{children}</FarmFooter>;
}
