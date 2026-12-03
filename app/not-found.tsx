import { UiNav, UiText } from "@/components/language-provider";
import Link from "next/link";
import { FarmPageFooter, FarmPageHeader } from "@/components/farm-page";

export default function NotFound() {
  return (
    <main className="min-h-screen bg-canvas">
      <FarmPageHeader />
      <section className="farm-dots mx-auto max-w-6xl px-4 py-16 text-center text-farm-950 sm:px-8 sm:py-24">
        <h1 className="hero-heading display-title"><UiText text={"Không tìm thấy trang"}/></h1>
        <p className="hero-caption mt-4 text-slate-700"><UiText text={"Kiểm tra lại địa chỉ hoặc chọn nơi bạn muốn đến."}/></p>
        <UiNav label="Điều hướng từ trang không tồn tại" className="hero-actions mt-6 flex flex-wrap justify-center gap-3">
          <Link href="/" className="action-motion inline-flex min-h-11 items-center rounded-lg bg-farm-900 px-5 text-sm font-semibold text-white hover:bg-farm-700"><UiText text={"Về FarmChain"}/></Link>
          <Link href="/trace" className="action-motion inline-flex min-h-11 items-center rounded-lg border border-farm-200 bg-white px-5 text-sm font-semibold hover:bg-farm-50"><UiText text={"Tra cứu mã lô"}/></Link>
          <Link href="/dashboard" className="action-motion inline-flex min-h-11 items-center rounded-lg border border-farm-200 bg-white px-5 text-sm font-semibold hover:bg-farm-50"><UiText text={"Vào Dashboard"}/></Link>
        </UiNav>
      </section>
      <div className="mx-auto max-w-[1500px] px-4 pb-4 sm:px-8"><FarmPageFooter /></div>
    </main>
  );
}
