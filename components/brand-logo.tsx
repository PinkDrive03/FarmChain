export function BrandMark({ className = "size-9" }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 40 40" className={className} fill="none">
      <path d="M20 36V20m0 7L9 17m11 6 10-10" stroke="currentColor" strokeWidth="2" />
      <path d="M20 26C9 27 5 21 5 10c10 0 16 6 15 16Z" fill="currentColor" fillOpacity=".55" />
      <path d="M20 22C19 11 24 5 36 4c0 12-5 18-16 18Z" fill="currentColor" />
      <path d="M8 36h24" stroke="currentColor" strokeWidth="2" />
    </svg>
  );
}

export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="inline-flex items-center gap-2.5">
      <BrandMark />
      {!compact && <span className="text-xl font-extrabold tracking-[-0.045em]">FarmChain</span>}
    </div>
  );
}
