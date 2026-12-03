import type { DashboardPage } from "@/lib/rbac";

export type FarmIconName = "grow" | "pack" | "quality" | "trace" | "logistics" | "records";

export function FarmIcon({ name, size = 48, className = "" }: { name: FarmIconName; size?: number; className?: string }) {
  return <img className={`farm-icon ${className}`} src={`/images/farmchain/icon-${name}.webp`} alt="" aria-hidden="true" width={size} height={size} style={{ width: size, height: size }} loading="lazy" decoding="async"/>;
}

export function pageIcon(page: DashboardPage): FarmIconName {
  if (["vung-trong", "mua-vu"].includes(page)) return "grow";
  if (["ban-giao", "tiep-nhan-dong-goi", "qr-xuat-kho"].includes(page)) return "logistics";
  if (["lo-nong-san", "dong-goi", "kho-nguyen-lieu", "kho-thanh-pham", "danh-muc"].includes(page)) return "pack";
  if (["kiem-duyet", "kiem-dinh-chat-luong", "yeu-cau-kiem-dinh", "ho-so-qa", "chung-nhan", "cach-ly-thu-hoi", "chat-luong-thu-hoi", "canh-bao-ai", "ai-monitoring"].includes(page)) return "quality";
  if (["truy-vet-nguon-goc", "giam-sat-chuoi", "blockchain-explorer"].includes(page)) return "trace";
  return "records";
}
