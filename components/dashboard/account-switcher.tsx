"use client";
import { useT } from "@/components/language-provider";

import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, LoaderCircle, UsersRound } from "lucide-react";
import type { Account } from "@/lib/api";

type AccountSwitcherProps = {
  current: Account;
  accounts: Account[];
  enabled: boolean;
  switching: boolean;
  onSwitch: (accountId: string) => void;
};

export function AccountSwitcher({ current, accounts, enabled, switching, onSwitch }: AccountSwitcherProps) {
  const uiText = useT();
  const [open, setOpen] = useState(() => typeof window !== "undefined" && new URLSearchParams(window.location.search).get("switcher") === "open");
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const close = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  return (
    <div className="relative" ref={rootRef}>
      <button
        type="button"
        onClick={() => enabled && setOpen((value) => !value)}
        className="flex min-h-11 items-center gap-2 rounded-xl border border-slate-300 bg-white p-1 pr-2 text-left transition hover:border-farm-300 hover:bg-farm-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-farm-100"
        aria-expanded={open}
        aria-label={uiText("Chuyển tài khoản Demo")}
      >
        {switching && <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />}
        <span className="text-sm font-semibold text-slate-800">{current.roleLabel}</span>
        {enabled && <ChevronDown className={`size-3.5 text-slate-400 transition ${open ? "rotate-180" : ""}`} />}
      </button>

      {enabled && open && (
        <div className="absolute right-0 top-[calc(100%+10px)] z-50 w-[min(340px,calc(100vw-24px))] overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-float">
          <div className="border-b border-slate-100 px-4 py-3">
            <p className="flex items-center gap-2 text-sm font-semibold text-slate-900"><UsersRound className="size-4 text-farm-700" /> {uiText(" Chuyển tài khoản Demo")}</p>
          </div>
          <div className="p-2">
            {accounts.map((account) => {
              const active = account.id === current.id;
              return (
                <button
                  key={account.id}
                  type="button"
                  disabled={switching || active}
                  onClick={() => { setOpen(false); onSwitch(account.id); }}
                  className="flex min-h-14 w-full items-center gap-3 rounded-xl p-3 text-left transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-farm-100 disabled:cursor-default"
                >
                  <span className="min-w-0 flex-1 text-sm font-semibold text-slate-800">{account.roleLabel}</span>
                  {active && <Check className="size-4 text-farm-600" />}
                </button>
              );
            })}
          </div>
          <div className="border-t border-slate-100 px-4 py-2.5 text-xs text-slate-500">{uiText("Chỉ có trong môi trường development/demo.")}</div>
        </div>
      )}
    </div>
  );
}

