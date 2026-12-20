import Link from "next/link";
import { ArrowRight, ArrowUpRight } from "lucide-react";
import { UiNav, UiText } from "@/components/language-provider";
import { FarmPageHeader } from "@/components/farm-page";
import { FarmFooter } from "@/components/farm-footer";
import { HomeEntrance } from "@/components/design/home-entrance";
import { FarmIcon } from "@/components/design/farm-icon";
import { JourneyStory } from "@/components/design/journey-story";
import { FARMCHAIN_DESCRIPTION } from "@/lib/brand";

export default function HomePage() {
  return <div className="marketing-site marketing-site--cover">
    <HomeEntrance/>
    <FarmPageHeader><UiNav label="Điều hướng chính" className="marketing-nav">
      <a href="#quy-trinh"><UiText text="Quy trình"/></a>
      <Link href="/trace"><UiText text="Tra cứu"/></Link><Link className="design-button" href="/dang-nhap"><UiText text="Đăng nhập"/><ArrowUpRight size={16}/></Link>
    </UiNav></FarmPageHeader>
    <main>
      <section className="marketing-hero marketing-hero--cover" aria-labelledby="home-title">
        <img className="marketing-cover-image" src="/images/farmchain/orchard.webp" alt="" fetchPriority="high"/>
        <div className="marketing-hero-copy">
          <h1 id="home-title" className="marketing-brand-title" data-home-reveal>Farm<span>Chain</span></h1>
          <p className="marketing-hero-tagline marketing-hero-tagline--system" data-home-reveal><UiText text={FARMCHAIN_DESCRIPTION}/></p>
          <div className="marketing-actions" data-home-reveal><Link href="/trace" className="design-button"><UiText text="Tra cứu sản phẩm"/><ArrowRight size={18}/></Link><Link href="/dang-nhap" className="design-button secondary"><UiText text="Đăng nhập quản lý"/></Link></div>
          <a className="marketing-scroll-link" href="#quy-trinh" data-home-reveal><UiText text="Xem quy trình"/><ArrowRight size={16}/></a>
        </div>
      </section>
      <JourneyStory/>
      <section className="marketing-trace-cta"><FarmIcon name="trace" size={100}/><h2><UiText text="Tra cứu nguồn gốc"/></h2><Link href="/trace" className="design-button"><UiText text="Mở trang tra cứu"/><ArrowUpRight size={18}/></Link></section>
    </main>
    <FarmFooter/>
  </div>;
}
