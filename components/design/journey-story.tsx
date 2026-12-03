"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ArrowRight } from "lucide-react";
import { useT } from "@/components/language-provider";
import { FarmIcon, type FarmIconName } from "./farm-icon";

const chapters: { key: string; icon: FarmIconName; label: string; title: string; body: string; image: string; alt: string; records: string[] }[] = [
  {
    key: "vung-trong", icon: "grow", label: "Vùng trồng",
    title: "Mọi thứ bắt đầu ở một khu vườn.",
    body: "Trước khi trở thành một lô hàng, nông sản có một nơi được gieo trồng và chăm sóc. Nông hộ ghi lại mùa vụ, ngày canh tác và những việc đã làm.",
    image: "orchard", alt: "Vườn xoài và những thùng nông sản vừa thu hoạch",
    records: ["Vùng trồng", "Mùa vụ", "Nhật ký canh tác"],
  },
  {
    key: "dong-goi", icon: "pack", label: "Đóng gói",
    title: "Thu hoạch xong, hành trình tiếp tục.",
    body: "Nông sản được bàn giao và đưa vào khu đóng gói. Khối lượng tiếp nhận, nguồn nguyên liệu và cách đóng gói được nối về cùng lô hàng.",
    image: "packhouse", alt: "Nông sản được tiếp nhận và phân loại tại khu đóng gói",
    records: ["Bàn giao", "Tiếp nhận", "Đóng gói"],
  },
  {
    key: "kiem-dinh", icon: "quality", label: "Kiểm định",
    title: "Có hồ sơ để kiểm tra.",
    body: "Bộ phận kiểm định đối chiếu thông tin và ghi nhận kết quả đánh giá. Những điểm cần bổ sung hoặc xử lý vẫn được theo dõi trong hồ sơ.",
    image: "story-inspection", alt: "Nhân viên kiểm định kiểm tra quả xoài bên phiếu ghi nhận",
    records: ["Hồ sơ kiểm định", "Kết quả đánh giá", "Chứng nhận"],
  },
  {
    key: "truy-xuat", icon: "trace", label: "Truy xuất",
    title: "Đến tay bạn, nguồn gốc vẫn ở đây.",
    body: "Một lần quét mã QR mở lại các chặng đã được ghi nhận. Bạn xem nguồn gốc, kết quả kiểm định và cảnh báo hiện tại ngay trên điện thoại.",
    image: "story-customer", alt: "Người mua xem hồ sơ nông sản trên điện thoại",
    records: ["Nguồn gốc", "Hành trình sản phẩm", "Cảnh báo"],
  },
];

export function JourneyStory() {
  const t = useT();
  const [active, setActive] = useState(0);
  const sections = useRef<(HTMLLIElement | null)[]>([]);

  useEffect(() => {
    let frame = 0;
    function update() {
      frame = 0;
      const middle = window.innerHeight * .5;
      let current = 0;
      sections.current.forEach((element, index) => {
        if (element && element.getBoundingClientRect().top <= middle) current = index;
      });
      setActive(current);
    }
    const schedule = () => { if (!frame) frame = requestAnimationFrame(update); };
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    update();
    return () => { window.removeEventListener("scroll", schedule); window.removeEventListener("resize", schedule); cancelAnimationFrame(frame); };
  }, []);

  return <section id="quy-trinh" className="journey-story" aria-labelledby="journey-heading">
    <header className="journey-intro"><div><p className="design-eyebrow">{t("TỪ VƯỜN ĐẾN TAY BẠN")}</p><h2 id="journey-heading">{t("Theo chân một lô nông sản.")}</h2></div><p>{t("Cuộn để đi từ khu vườn, qua đóng gói và kiểm định, đến lần quét QR đầu tiên.")}</p></header>
    <div className="journey-layout">
      <div className="journey-visual">
        <nav className="journey-progress" aria-label={t("Các chặng hành trình")}>
          {chapters.map((chapter, index) => <a key={chapter.key} href={`#hanh-trinh-${chapter.key}`} aria-current={index === active ? "step" : undefined}><span>{String(index + 1).padStart(2, "0")}</span><strong>{t(chapter.label)}</strong></a>)}
        </nav>
        <div className="journey-photo-frame">
          {chapters.map((chapter, index) => <img key={chapter.key} className="journey-photo" data-active={index === active} src={`/images/farmchain/${chapter.image}.webp`} alt={index === active ? t(chapter.alt) : ""} aria-hidden={index !== active} loading={index === 0 ? "eager" : "lazy"}/>)}
          <span className="journey-photo-counter" aria-hidden="true">{String(active + 1).padStart(2, "0")} <span>/ 04</span></span>
        </div>
      </div>
      <ol className="journey-chapters">
        {chapters.map((chapter, index) => <li key={chapter.key} ref={element => { sections.current[index] = element; }} id={`hanh-trinh-${chapter.key}`} data-active={index === active}>
          <img className="journey-mobile-photo" src={`/images/farmchain/${chapter.image}.webp`} alt={t(chapter.alt)} loading="lazy"/>
          <div className="journey-chapter-copy"><div className="journey-chapter-label"><FarmIcon name={chapter.icon} size={42}/><span>{String(index + 1).padStart(2, "0")} <span>/</span> {t(chapter.label)}</span></div><h3>{t(chapter.title)}</h3><p>{t(chapter.body)}</p>
            <dl className="journey-records"><dt>{t("Được ghi nhận")}</dt><dd>{chapter.records.map(record => <span key={record}>{t(record)}</span>)}</dd></dl>
            {index === chapters.length - 1 && <Link href="/trace" className="journey-try-link">{t("Thử tra cứu sản phẩm")}<ArrowRight size={18}/></Link>}
          </div>
        </li>)}
      </ol>
    </div>
  </section>;
}
