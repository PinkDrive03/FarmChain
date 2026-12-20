"use client";
import { useT } from "@/components/language-provider";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "motion/react";
import { Moon, Sun } from "lucide-react";
import { FarmIcon, type FarmIconName } from "@/components/design/farm-icon";
import { FarmPageHeader } from "@/components/farm-page";
import { FarmChainMascot } from "@/components/mascot/farmchain-mascot";
import { useFarmMotion } from "@/components/motion-preference";
import type { Account, Role } from "@/lib/api";

type LoginScreenProps = {
  accounts: Account[];
  credentialsBusy: boolean;
  error: string;
  demoLoading: boolean;
  demoUnavailable: boolean;
  demoEnabled: boolean;
  appearance: "light" | "dark";
  appearanceReady: boolean;
  onAppearanceChange: (appearance: "light" | "dark") => void;
  onRetryDemo: () => void;
  onCredentialsLogin: (email: string, password: string) => void;
};

const roleArtwork: Record<Role, FarmIconName> = { FARMER: "grow", PACKER: "pack", QA: "quality", ADMIN: "records", CUSTOMER: "trace" };
const roleOrder: Role[] = ["FARMER", "PACKER", "ADMIN", "CUSTOMER"];
const roleNames: Record<Role,string> = { FARMER:"Nông dân / Nông hộ", PACKER:"Cơ sở thu mua & đóng gói", QA:"Kiểm định chất lượng", ADMIN:"Quản trị hệ thống", CUSTOMER:"Người tiêu dùng" };

export function LoginScreen({
  accounts, credentialsBusy, error, demoLoading, demoUnavailable, demoEnabled, appearance, appearanceReady, onAppearanceChange, onRetryDemo, onCredentialsLogin,
}: LoginScreenProps) {
  const uiText = useT();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showCredentials, setShowCredentials] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const reduced = useFarmMotion();
  const [selectedAccountId, setSelectedAccountId] = useState<string | null>(null);
  const busy = credentialsBusy;
  const hasDemo = accounts.length > 0 || demoEnabled;
  const orderedAccounts = accounts.filter(a=>roleOrder.includes(a.role)).sort((a, b) => roleOrder.indexOf(a.role) - roleOrder.indexOf(b.role));

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!busy) onCredentialsLogin(email.trim(), password);
  }

  function selectDemo(account: Account) {
    setSelectedAccountId(account.id);
    setEmail(account.email);
    setPassword(account.demoPassword ?? "");
    setShowCredentials(true);
  }

  return (
    <div className="auth-site min-h-screen bg-canvas">
      <FarmPageHeader>
        <div className="auth-header-actions">
          <button type="button" className="auth-theme-toggle" data-theme-toggle disabled={!appearanceReady} aria-label={uiText(appearance === "dark" ? "Chuyển sang giao diện sáng" : "Chuyển sang giao diện tối")} onClick={() => onAppearanceChange(appearance === "dark" ? "light" : "dark")}>
            {appearance === "dark" ? <Moon size={18}/> : <Sun size={18}/>}
            <span>{uiText(appearance === "dark" ? "Tối" : "Sáng")}</span>
          </button>
          <Link href="/" className="action-motion inline-flex min-h-10 items-center px-2 text-sm font-semibold text-farm-950 hover:underline">{uiText("Về trang chủ")}</Link>
        </div>
      </FarmPageHeader>
      <main className="auth-layout">
        <aside className="auth-story" aria-labelledby="auth-welcome-title">
          <h2 id="auth-welcome-title">{uiText("Đăng nhập để")} <span>{uiText("sử dụng FarmChain")}</span></h2>
          <div className="auth-mascot" aria-hidden="true"><FarmChainMascot state="wave" size={280} variant="welcome"/></div>
        </aside>
        <section aria-labelledby="login-heading" className="auth-panel workspace-content">
          <h1 id="login-heading" className="text-3xl font-extrabold tracking-tight text-farm-950 sm:text-4xl">{uiText("Đăng nhập")}</h1>
          {demoUnavailable ? <div role="status" className="mt-4 rounded-lg border border-farm-200 bg-farm-50 p-3 text-sm"><p>{uiText("Chưa kết nối được máy chủ. Đang thử kết nối lại.")}</p><button type="button" disabled={demoLoading} onClick={onRetryDemo} className="mt-2 min-h-11 font-semibold underline">{uiText(demoLoading ? "Đang kết nối…" : "Thử lại")}</button></div> : error && <p role="alert" className="mt-4 rounded-lg border border-farm-200 bg-farm-50 p-3 text-sm font-medium">{uiText(error)}</p>}

          {hasDemo && (
            <div className="mt-5">
              <h2 className="mb-2 text-sm font-semibold text-slate-600">{uiText("Chọn tài khoản truy cập")}</h2>
              {demoLoading && !demoUnavailable && !accounts.length && <p role="status" className="mb-2 text-sm text-slate-600">{uiText("Đang tải tài khoản…")}</p>}
              <ul className="auth-roles">
                {orderedAccounts.map((account) => (
                  <li key={account.id} className="list-item-enter">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => selectDemo(account)}
                      aria-pressed={selectedAccountId === account.id}
                      className="ink-row row-motion flex min-h-12 w-full items-center justify-between gap-3 px-2 py-2.5 text-left disabled:opacity-60 sm:px-3"
                    >
                      <FarmIcon name={roleArtwork[account.role]} size={38}/><span className="auth-role-label ink-row-title min-w-0 text-sm font-semibold text-slate-950 sm:text-base">{account.roleLabel}<small className="block text-xs font-normal text-slate-600">{account.fullName}</small></span>
                      {selectedAccountId === account.id && <span className="shrink-0 text-sm font-semibold text-farm-800">{uiText("Đã điền")}</span>}
                    </button>
                  </li>
                ))}
                {demoEnabled && roleOrder.filter(role => !accounts.some(account=>account.role===role)).map(role=><li key={role}><button type="button" disabled className="ink-row flex min-h-12 w-full items-center gap-3 px-2 py-2.5 text-left opacity-60 sm:px-3"><FarmIcon name={roleArtwork[role]} size={38}/><span className="auth-role-label ink-row-title text-sm font-semibold sm:text-base">{uiText(roleNames[role])}</span></button></li>)}
              </ul>
              <button
                type="button"
                aria-expanded={showCredentials}
                aria-controls={showCredentials ? "credentials" : undefined}
                className="mt-3 min-h-11 text-left text-sm font-semibold text-farm-800 underline underline-offset-4"
                onClick={() => setShowCredentials((open) => !open)}
              >
                {showCredentials ? uiText("Ẩn đăng nhập bằng email") : uiText("Đăng nhập bằng email")}
              </button>
            </div>
          )}

          <AnimatePresence initial={false}>
            {(!hasDemo || showCredentials) && (
              <motion.form
                id="credentials"
                onSubmit={submit}
                initial={reduced ? false : { height: 0, opacity: 0, y: 16, overflow: "hidden" }}
                animate={{ height: "auto", opacity: 1, y: 0, transitionEnd: { overflow: "visible" } }}
                exit={reduced ? { transition: { duration: 0 } } : { height: 0, opacity: 0, y: -8, overflow: "hidden", pointerEvents: "none" }}
                transition={{ duration: reduced ? 0 : 0.32, ease: "easeOut" }}
                className="credentials-motion mt-4 space-y-4"
              >
                <label className="block text-sm font-semibold text-slate-700">
                  Email
                  <input required type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} className="field-control mt-2" />
                </label>
                <div>
                  <label htmlFor="login-password" className="block text-sm font-semibold text-slate-700">{uiText("Mật khẩu")}</label>
                  <div className="mt-2 flex gap-2">
                    <input id="login-password" required type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} className="field-control min-w-0" />
                    <button type="button" aria-controls="login-password" aria-pressed={showPassword} onClick={() => setShowPassword((show) => !show)} className="action-motion shrink-0 rounded-lg border border-farm-200 px-3 text-sm font-semibold text-farm-800 hover:bg-farm-50">{showPassword ? uiText("Ẩn") : uiText("Hiện")}</button>
                  </div>
                </div>
                <button type="submit" disabled={busy || !email.trim() || !password} className="action-motion min-h-12 w-full rounded-xl bg-farm-700 px-5 font-semibold text-white hover:bg-farm-800 disabled:opacity-60">
                  {credentialsBusy ? uiText("Đang đăng nhập…") : uiText("Đăng nhập")}
                </button>
              </motion.form>
            )}
          </AnimatePresence>
        </section>
      </main>
    </div>
  );
}
