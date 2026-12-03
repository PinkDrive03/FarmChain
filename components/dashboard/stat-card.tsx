import type { LucideIcon } from "lucide-react";
import { ArrowUpRight } from "lucide-react";

type StatCardProps = {
  label: string;
  value: string;
  unit: string;
  change: string;
  icon: LucideIcon;
  tone: "emerald" | "lime" | "teal" | "amber";
};

const tones = {
  emerald: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  lime: "bg-lime-50 text-lime-700 ring-lime-100",
  teal: "bg-teal-50 text-teal-700 ring-teal-100",
  amber: "bg-amber-50 text-amber-700 ring-amber-100",
};

export function StatCard({ label, value, unit, change, icon: Icon, tone }: StatCardProps) {
  return (
    <article className="group rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card transition duration-200 hover:-translate-y-0.5 hover:border-farm-200 hover:shadow-lg hover:shadow-farm-950/5">
      <div className="flex items-start justify-between">
        <div className={`grid size-11 place-items-center rounded-xl ring-1 ${tones[tone]}`}>
          <Icon className="size-5" strokeWidth={2} />
        </div>
        <ArrowUpRight className="size-4 text-slate-300 transition group-hover:text-farm-500" />
      </div>
      <p className="mt-5 text-sm font-medium text-slate-500">{label}</p>
      <div className="mt-1 flex items-baseline gap-2">
        <span className="text-[30px] font-bold tracking-[-0.04em] text-slate-900">{value}</span>
        <span className="text-xs font-medium text-slate-400">{unit}</span>
      </div>
      <p className="mt-3 text-xs font-medium text-farm-600">{change}</p>
    </article>
  );
}
