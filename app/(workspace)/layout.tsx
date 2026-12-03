import { UiText } from "@/components/language-provider";
import { DashboardShell } from "@/components/dashboard/dashboard-shell";

export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <noscript><style>{".js-workspace{display:none}"}</style><p className="p-6"><UiText text={"Bật JavaScript để đăng nhập vào FarmChain."}/></p></noscript>
      <div className="js-workspace"><DashboardShell>{children}</DashboardShell></div>
    </>
  );
}
