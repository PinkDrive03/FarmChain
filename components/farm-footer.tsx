"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { ArrowUp, ArrowUpRight, Check, Copy, Mail, MapPin, Phone } from "lucide-react";
import { BrandLogo } from "@/components/brand-logo";
import { useT } from "@/components/language-provider";

const contact = { address: "UEH", phone: "0389580739", email: "ngchlee1520@gmail.com", map: "https://www.google.com/maps/search/?api=1&query=UEH" };

export function FarmFooter({ workspace = false, children }: { workspace?: boolean; children?: ReactNode }) {
  const t = useT();
  const [copyState, setCopyState] = useState<"idle" | "copied" | "error">("idle");
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  async function copyEmail() {
    try { await navigator.clipboard.writeText(contact.email); setCopyState("copied"); }
    catch { setCopyState("error"); }
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setCopyState("idle"), 3000);
  }
  const links = workspace
    ? [["Tổng quan", "/dashboard/tong-quan"], ["Trang chủ", "/"], ["Tra cứu sản phẩm", "/trace"]]
    : [["Trang chủ", "/"], ["Quy trình", "/#quy-trinh"], ["Tra cứu sản phẩm", "/trace"], ["Đăng nhập hệ thống", "/dang-nhap"]];
  return <footer className={`contact-footer${workspace ? " contact-footer--workspace" : ""}`} aria-label={t("Thông tin FarmChain")}>
    <div className="contact-footer-main">
      <div className="contact-footer-info">
        <Link href="/" className="contact-footer-brand" aria-label="FarmChain"><BrandLogo/></Link>
        <p className="contact-footer-description">{t("Quản lý và truy xuất nông sản.")}</p>
        <address>
          <div><MapPin size={20}/><p><strong>{t("Địa chỉ:")}</strong> {contact.address}<a href={contact.map} target="_blank" rel="noreferrer" className="contact-map-link">{t("Xem bản đồ")}<ArrowUpRight size={15}/></a></p></div>
          <div><Mail size={20}/><p><strong>Email:</strong> <a href={`mailto:${contact.email}`}>{contact.email}</a></p><button type="button" className="contact-copy" onClick={copyEmail} aria-live="polite">{copyState === "copied" ? <Check size={15}/> : <Copy size={15}/>} {t(copyState === "copied" ? "Đã sao chép" : copyState === "error" ? "Chưa sao chép được" : "Sao chép email")}</button></div>
          <div><Phone size={20}/><p><strong>{t("Điện thoại:")}</strong> <a href={`tel:${contact.phone}`}>{contact.phone}</a></p></div>
        </address>
        {children}
      </div>
      <nav aria-label={t("Liên kết chân trang")}><h2>{t("Liên kết")}</h2>{links.map(([label, href]) => <Link key={href} href={href}>{t(label)}<ArrowUpRight size={14}/></Link>)}</nav>
    </div>
    <div className="contact-footer-bottom"><small>© 2026 FarmChain</small><button type="button" onClick={() => window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" })}><ArrowUp size={17}/>{t("Lên đầu trang")}</button></div>
  </footer>;
}
