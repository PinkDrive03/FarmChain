import Link from "next/link";
import { ArrowRight, ArrowUpRight } from "lucide-react";
import { UiNav, UiText } from "@/components/language-provider";
import { FarmPageHeader } from "@/components/farm-page";
import { BrandLogo } from "@/components/brand-logo";
import { FarmIcon } from "@/components/design/farm-icon";
import { JourneyStory } from "@/components/design/journey-story";

export default function HomePage() {
  return <div className="marketing-site marketing-site--cover">
    <FarmPageHeader><UiNav label="Điều hướng chính" className="marketing-nav">
      <a href="#quy-trinh"><UiText text="Quy trình"/></a><a href="#ket-noi"><UiText text="Kết nối"/></a>
      <Link href="/trace"><UiText text="Tra cứu"/></Link><Link className="design-button" href="/dang-nhap"><UiText text="Đăng nhập"/><ArrowUpRight size={16}/></Link>
    </UiNav></FarmPageHeader>
    <main>
      <section className="marketing-hero marketing-hero--cover" aria-labelledby="home-title">
        <img className="marketing-cover-image" src="/images/farmchain/orchard.webp" alt="" fetchPriority="high"/>
        <div className="marketing-hero-copy"><p className="design-eyebrow"><UiText text="QUẢN LÝ & TRUY XUẤT NÔNG SẢN"/></p>
          <h1 id="home-title" className="marketing-brand-title">Farm<span>Chain</span></h1>
          <p className="marketing-hero-tagline"><UiText text="Quản lý chuỗi nông sản."/><br/><UiText text="Truy xuất bằng một mã QR."/></p>
          <div className="marketing-actions"><Link href="/trace" className="design-button"><UiText text="Tra cứu sản phẩm"/><ArrowRight size={18}/></Link><Link href="/dang-nhap" className="design-button secondary"><UiText text="Vào không gian làm việc"/></Link></div>
          <a className="marketing-scroll-link" href="#quy-trinh"><span>01 — 04</span><UiText text="Khám phá hành trình"/><ArrowRight size={16}/></a>
        </div>
      </section>
      <JourneyStory/>
      <section id="ket-noi" className="marketing-connection marketing-section">
        <div className="marketing-editorial-photo"><img src="/images/farmchain/packhouse.webp" alt="" loading="lazy"/></div>
        <div><p className="design-eyebrow"><UiText text="CÙNG LÀM, CÙNG ĐỐI CHIẾU"/></p><h2><UiText text="Mỗi bên một việc."/><br/><UiText text="Cùng một hồ sơ."/></h2>
          <div className="marketing-roles">{[{icon:"grow" as const,title:"Nông hộ",detail:"Quản lý vùng trồng, mùa vụ và bàn giao."},{icon:"pack" as const,title:"Đơn vị đóng gói",detail:"Tiếp nhận, đóng gói và phát hành mã truy xuất."},{icon:"quality" as const,title:"Bộ phận kiểm định",detail:"Đánh giá hồ sơ, ghi nhận kết quả và xử lý vấn đề."}].map(r=><Link href="/dang-nhap" key={r.icon}><FarmIcon name={r.icon} size={44}/><div><strong><UiText text={r.title}/></strong><p><UiText text={r.detail}/></p></div><ArrowUpRight size={18}/></Link>)}</div>
        </div>
      </section>
      <section className="marketing-trace-cta"><FarmIcon name="trace" size={100}/><div><p className="design-eyebrow"><UiText text="BẠN ĐANG CẦM MỘT SẢN PHẨM?"/></p><h2><UiText text="Bắt đầu bằng mã trên tem."/></h2><p><UiText text="Quét QR hoặc nhập mã để mở hồ sơ sản phẩm."/></p></div><Link href="/trace" className="design-button"><UiText text="Mở trang tra cứu"/><ArrowUpRight size={18}/></Link></section>
    </main>
    <footer className="marketing-footer"><div><BrandLogo/><p><UiText text="Kết nối hành trình nông sản."/></p></div><nav aria-label="FarmChain"><Link href="/trace"><UiText text="Tra cứu"/></Link><Link href="/dang-nhap"><UiText text="Đăng nhập hệ thống"/></Link></nav><small>© 2026 FarmChain</small></footer>
  </div>;
}
