import { UiNav, UiText } from "@/components/language-provider";
import Link from "next/link";
import { FarmPageFooter, FarmPageHeader } from "@/components/farm-page";
import { HomeMascot } from "@/components/mascot/home-mascot";
import { Reveal } from "@/components/page-motion";

const steps = [
  { title: "Ghi nhận tại vùng trồng", detail: "Nông hộ tạo lô, ghi khối lượng dự kiến và ngày thu hoạch." },
  { title: "Tiếp nhận và đóng gói", detail: "Cơ sở đóng gói ghi nhận khối lượng thực nhận và hồ sơ đóng gói." },
  { title: "Kiểm duyệt chất lượng", detail: "Bộ phận QA xem hồ sơ và ghi nhận kết quả kiểm duyệt." },
  { title: "Tra cứu nguồn gốc", detail: "Người mua nhập mã lô để xem thông tin và hành trình nông sản." },
];

export default function HomePage() {
  return (
    <>
      <FarmPageHeader>
        <UiNav label="Điều hướng chính" className="flex flex-wrap items-center gap-1.5 sm:gap-5">
          <a href="#quy-trinh" className="action-motion hidden min-h-10 items-center px-2 text-sm font-semibold hover:underline sm:inline-flex"><UiText text={"Quy trình"}/></a>
          <Link href="/trace" className="action-motion inline-flex min-h-10 items-center px-2 text-sm font-semibold hover:underline"><UiText text={"Tra cứu"}/></Link>
          <Link href="/dang-nhap" className="action-motion inline-flex min-h-10 items-center rounded-lg bg-farm-900 px-3 text-sm font-semibold text-white hover:bg-farm-700 sm:px-4"><UiText text={"Đăng nhập"}/></Link>
        </UiNav>
      </FarmPageHeader>

      <main>
        <section className="farm-dots overflow-hidden border-b border-farm-200">
          <div className="mx-auto grid min-h-[620px] max-w-6xl items-center gap-8 px-4 py-12 sm:px-8 sm:py-16 md:grid-cols-[minmax(0,1.12fr)_minmax(360px,0.88fr)] md:gap-12 lg:py-20">
            <div className="min-w-0">
              <h1 className="hero-wordmark max-w-[10ch]">Farm<span>Chain</span></h1>
              <p className="hero-caption mt-5 max-w-xl text-base leading-relaxed text-slate-700 sm:text-xl"><UiText text={"Nền tảng quản lý và truy xuất nguồn gốc nông sản xuyên suốt từ vùng trồng đến người tiêu dùng."}/></p>
              <div className="hero-actions mt-8 flex flex-wrap gap-3">
                <Link href="/trace" className="action-motion inline-flex min-h-12 items-center rounded-lg bg-farm-900 px-5 text-sm font-semibold text-white hover:bg-farm-700"><UiText text={"Tra cứu mã lô"}/></Link>
                <Link href="/dang-nhap" className="action-motion inline-flex min-h-12 items-center rounded-lg border border-farm-300 bg-white px-5 text-sm font-semibold text-farm-950 hover:bg-farm-50"><UiText text={"Đăng nhập hệ thống"}/></Link>
              </div>
            </div>
            <div className="hero-art home-hero-art relative rounded-[2rem] border border-farm-200 bg-white/55 p-5 shadow-[0_24px_80px_-38px_rgba(24,80,47,0.5)] sm:p-8">
              <span aria-hidden="true" className="absolute left-5 top-5 size-3 rounded-full bg-lime-400" />
              <span aria-hidden="true" className="absolute right-8 top-10 size-5 rounded-full bg-amber-300" />
              <HomeMascot />
            </div>
          </div>
        </section>

        <Reveal className="home-reveal border-t border-farm-200">
          <section id="quy-trinh" className="mx-auto grid max-w-6xl items-start gap-6 px-4 py-10 sm:px-8 sm:py-16 md:grid-cols-[minmax(0,0.75fr)_minmax(0,1.25fr)] md:gap-12">
            <h2 className="display-title text-farm-950"><UiText text={"Hành trình của một lô"}/></h2>
            <ol className="border-y border-slate-200">
              {steps.map((step, index) => (
                <li key={step.title} data-reveal className="trace-step relative flex gap-4 py-4 sm:gap-5">
                  <span aria-hidden="true" className="home-step-number relative z-10 grid size-8 shrink-0 place-items-center rounded-lg bg-farm-900 text-sm font-bold text-white">{index + 1}</span>
                  <div>
                    <h3 className="font-bold text-farm-950 sm:text-lg"><UiText text={step.title}/></h3>
                    <p className="mt-1 text-sm leading-relaxed text-slate-700 sm:text-base"><UiText text={step.detail}/></p>
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </Reveal>

      </main>

      <div className="mx-auto max-w-[1500px] px-4 pb-4 sm:px-8"><FarmPageFooter animateWordmark={false} /></div>
    </>
  );
}
