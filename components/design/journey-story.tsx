"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowRight, Sparkles } from "lucide-react";
import { useT } from "@/components/language-provider";
import { useFarmMotion } from "@/components/motion-preference";

const chapters = [
  {
    key: "vung-trong", label: "Vùng trồng", title: "Bắt đầu từ vùng trồng",
    speech: "Ở khu vườn này, nông hộ ghi lại vùng trồng, mùa vụ và những lần chăm sóc cây.",
    reply: "Đến khi thu hoạch, mỗi lô có mã riêng để theo dõi tiếp!",
    image: "orchard", mascot: "farmer", alt: "Mầm Mơ ôm thùng nông sản tại vùng trồng",
  },
  {
    key: "dong-goi", label: "Đóng gói", title: "Theo lô đến nơi đóng gói",
    speech: "Nông sản được cân nhận, phân loại rồi đóng gói thành các lô thành phẩm.",
    reply: "Tách hay gộp lô, nguồn nguyên liệu vẫn được ghi lại đầy đủ.",
    image: "packhouse", mascot: "packer", alt: "Mầm Mơ phụ trách tiếp nhận và đóng gói",
  },
  {
    key: "kiem-dinh", label: "Kiểm định", title: "Đến lượt QA kiểm tra",
    speech: "QA đối chiếu hồ sơ, ghi kết quả kiểm định và yêu cầu bổ sung khi cần.",
    reply: "Kết quả do QA ban hành, rồi chuyển về đơn vị đóng gói.",
    image: "story-inspection", mascot: "qa", alt: "Mầm Mơ cầm kính lúp và phiếu kiểm định",
  },
  {
    key: "truy-xuat", label: "Truy xuất", title: "Quét tem, xem nguồn gốc",
    speech: "Bạn quét QR hoặc nhập mã lô để xem nguồn gốc, hành trình và kết quả kiểm định.",
    reply: "Nếu lô bị thu hồi, hồ sơ sẽ hiện cảnh báo để bạn biết.",
    image: "story-customer", mascot: "buyer", alt: "Mầm Mơ hướng dẫn quét mã QR sản phẩm",
  },
];

export function JourneyStory() {
  const t = useT();
  const reduced = useFarmMotion();
  const [active, setActive] = useState(0);
  const root = useRef<HTMLElement>(null);
  const sections = useRef<(HTMLLIElement | null)[]>([]);

  useEffect(() => {
    let frame = 0;
    const header = document.querySelector(".marketing-site > header");
    function update() {
      frame = 0;
      let current = 0;
      sections.current.forEach((element, index) => {
        if (element && element.getBoundingClientRect().top <= innerHeight * .55) current = index;
      });
      setActive(current);
    }
    function resize() {
      root.current?.style.setProperty("--comic-header-offset", `${(header?.getBoundingClientRect().height ?? 86) + 8}px`);
      schedule();
    }
    function schedule() { if (!frame) frame = requestAnimationFrame(update); }
    const observer = new ResizeObserver(resize);
    if (header) observer.observe(header);
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", resize);
    resize();
    return () => { observer.disconnect(); window.removeEventListener("scroll", schedule); window.removeEventListener("resize", resize); cancelAnimationFrame(frame); };
  }, []);

  useEffect(() => {
    const story = root.current;
    if (!story || reduced || typeof IntersectionObserver === "undefined") return;
    const nodes = Array.from(story.querySelectorAll<HTMLElement>("[data-comic-panel]"));
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        (entry.target as HTMLElement).dataset.comicReveal = "shown";
        observer.unobserve(entry.target);
      });
    }, { threshold: .12 });
    nodes.forEach(node => {
      if (node.getBoundingClientRect().top > innerHeight * .9) node.dataset.comicReveal = "pending";
      observer.observe(node);
    });
    return () => { observer.disconnect(); nodes.forEach(node => { delete node.dataset.comicReveal; }); };
  }, [reduced]);

  return <section ref={root} id="quy-trinh" className="journey-story mammo-story" aria-labelledby="journey-heading">
    <header className="mammo-welcome" data-comic-panel>
      <div className="mammo-welcome-art">
        <span className="mammo-halo" aria-hidden="true"/>
        <img className="mammo-welcome-character" src="/mascots/comic/welcome.webp" alt={t("Mầm Mơ vẫy tay chào")} width={800} height={800} loading="lazy"/>
        <span className="mammo-nameplate">{t("Mầm Mơ")}<span>FarmChain</span></span>
      </div>
      <div className="mammo-welcome-copy mammo-speech">
        <Sparkles size={28} aria-hidden="true"/>
        <h2 id="journey-heading">{t("Chào bạn, mình là Mầm Mơ!")}</h2>
        <p>{t("Mình là trợ lý của FarmChain. Cùng mình theo một lô nông sản, từ khu vườn đến chiếc tem QR nhé!")}</p>
        <a href="#hanh-trinh-vung-trong" className="mammo-start">{t("Đi cùng Mầm Mơ")}<ArrowDown size={19}/></a>
      </div>
    </header>

    <div className="mammo-pages">
      <nav className="journey-progress mammo-progress" aria-label={t("Các chặng hành trình")}>
        {chapters.map((chapter, index) => <a key={chapter.key} href={`#hanh-trinh-${chapter.key}`} aria-current={index === active ? "step" : undefined}><span>{String(index + 1).padStart(2, "0")}</span><strong>{t(chapter.label)}</strong></a>)}
      </nav>
      <ol className="journey-chapters mammo-chapters">
        {chapters.map((chapter, index) => <li key={chapter.key} ref={element => { sections.current[index] = element; }} id={`hanh-trinh-${chapter.key}`} data-active={index === active} data-comic-panel>
          <header className="mammo-chapter-heading"><span className="mammo-episode">{String(index + 1).padStart(2, "0")}</span><h3>{t(chapter.title)}</h3></header>
          <div className="mammo-scene">
            <img className="mammo-scene-photo" src={`/images/farmchain/${chapter.image}.webp`} alt="" aria-hidden="true" loading="lazy"/>
            <span className="mammo-scene-dots" aria-hidden="true"/>
            <img className="mammo-character" src={`/mascots/comic/${chapter.mascot}.webp`} alt={t(chapter.alt)} width={800} height={800} loading="lazy"/>
            <div className="mammo-speech mammo-speech--main"><p>{t(chapter.speech)}</p></div>
            <div className="mammo-speech mammo-speech--reply"><p>{t(chapter.reply)}</p>{index === chapters.length - 1 && <Link href="/trace" className="mammo-trace-link">{t("Tra cứu sản phẩm")}<ArrowRight size={18}/></Link>}</div>
          </div>
        </li>)}
      </ol>
    </div>
  </section>;
}
