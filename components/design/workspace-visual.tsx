import { FarmIcon, type FarmIconName } from "./farm-icon";
import type { Role } from "@/lib/api";

const artwork: Record<Role, { icon: FarmIconName; photo: string }> = {
  FARMER: { icon: "grow", photo: "orchard" },
  PACKER: { icon: "pack", photo: "packhouse" },
  QA: { icon: "quality", photo: "packhouse" },
  ADMIN: { icon: "records", photo: "orchard" },
  CUSTOMER: { icon: "trace", photo: "produce" },
};

export function WorkspaceVisual({ role }: { role: Role }) {
  const { icon, photo } = artwork[role];
  return <div className="workspace-visual" aria-hidden="true"><img src={`/images/farmchain/${photo}.webp`} alt=""/><div><FarmIcon name={icon} size={62}/></div></div>;
}
