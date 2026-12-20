"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { BrandLogo } from "@/components/brand-logo";
import { useT } from "@/components/language-provider";
import { FARMCHAIN_DESCRIPTION } from "@/lib/brand";

let played = false;

export function HomeEntrance() {
  const t = useT();
  const [visible, setVisible] = useState(!played);
  const overlay = useRef<HTMLDivElement>(null);
  const dismiss = useRef(() => {});

  useLayoutEffect(() => {
    if (!visible || !overlay.current) return;
    const layer = overlay.current;
    const root = layer.closest<HTMLElement>(".marketing-site");
    const target = root?.querySelector<HTMLElement>("header [data-farm-brand]");
    const brand = layer.querySelector<HTMLElement>(".home-intro-brand");
    const media = matchMedia("(prefers-reduced-motion: reduce)");
    if (!root || !target || !brand || media.matches || scrollY > 40 || !brand.animate) {
      played = true;
      setVisible(false);
      return;
    }

    const animations: Animation[] = [];
    const background = Array.from(root.children).filter((node): node is HTMLElement => node instanceof HTMLElement && node !== layer);
    const inertBefore = background.map(node => node.inert);
    const previousFocus = document.activeElement instanceof HTMLElement && !layer.contains(document.activeElement) && document.activeElement !== document.body ? document.activeElement : null;
    let finished = false;
    let timeout: ReturnType<typeof setTimeout> | undefined;
    function restore() {
      delete root!.dataset.intro;
      background.forEach((node, index) => { node.inert = inertBefore[index]; });
      animations.forEach(animation => animation.cancel());
      clearTimeout(timeout);
    }
    function finish() {
      if (finished) return;
      finished = true;
      played = true;
      const restoreFocus = document.activeElement === layer;
      restore();
      setVisible(false);
      if (restoreFocus) (previousFocus && previousFocus !== document.body && previousFocus.isConnected ? previousFocus : target)?.focus({ preventScroll: true });
    }
    dismiss.current = finish;
    const animate = (element: Element | null, frames: Keyframe[], options: KeyframeAnimationOptions) => {
      if (!element) return;
      const animation = element.animate(frames, { fill: "both", ...options });
      animations.push(animation);
      return animation;
    };
    try {
      const destination = target.getBoundingClientRect();
      const natural = brand.getBoundingClientRect();
      if (!natural.width || !destination.width) { finish(); return; }
      const scale = Math.min(2.8, (innerWidth - 48) / natural.width);
      const start = `translate(${(innerWidth - natural.width * scale) / 2}px, ${Math.max(80, innerHeight * .42 - natural.height * scale / 2)}px) scale(${scale})`;
      const end = `translate(${destination.left}px, ${destination.top}px) scale(${destination.width / natural.width})`;
      root.dataset.intro = "active";
      background.forEach(node => { node.inert = true; });
      layer.focus({ preventScroll: true });
      const logo = animate(brand, [
        { offset: 0, opacity: 0, transform: start, filter: "blur(8px)", color: "#f5f8ed" },
        { offset: .18, opacity: 1, transform: start, filter: "blur(0px)", color: "#f5f8ed" },
        { offset: .56, opacity: 1, transform: start, color: "#f5f8ed", easing: "cubic-bezier(.22,.68,.15,1)" },
        { offset: 1, opacity: 1, transform: end, color: getComputedStyle(target).color },
      ], { duration: 4000, easing: "linear" });
      animate(layer.querySelector(".home-intro-tagline"), [
        { offset: 0, opacity: 0, transform: "translate(-50%, 14px)" },
        { offset: .2, opacity: 1, transform: "translate(-50%, 0)" },
        { offset: .76, opacity: 1, transform: "translate(-50%, 0)" },
        { offset: 1, opacity: 0, transform: "translate(-50%, -10px)" },
      ], { delay: 650, duration: 2050, easing: "linear" });
      animate(layer.querySelector(".home-intro-scene"), [{ opacity: 1 }, { opacity: 0 }], { delay: 2400, duration: 1500 });
      animate(layer.querySelector(".home-intro-photo"), [{ transform: "scale(1.12)" }, { transform: "scale(1.01)" }], { duration: 4100, easing: "ease-out" });
      animate(layer.querySelector(".home-intro-progress span"), [{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: 4000, easing: "linear" });
      root.querySelectorAll("[data-home-reveal]").forEach((node, index) => {
        animate(node, [{ opacity: 0, transform: "translateY(22px)" }, { opacity: 1, transform: "translateY(0)" }], { delay: 2850 + index * 120, duration: 650, easing: "cubic-bezier(.2,.7,.2,1)" });
      });
      animate(root.querySelector("header nav"), [{ opacity: 0 }, { opacity: 1 }], { delay: 3200, duration: 700 });
      logo?.finished.then(finish).catch(() => {});
      timeout = setTimeout(finish, 4700);
    } catch { finish(); }
    const onVisibility = () => { if (document.hidden) finish(); };
    window.addEventListener("resize", finish, { passive: true });
    window.addEventListener("scroll", finish, { passive: true });
    media.addEventListener("change", finish);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      finished = true;
      restore();
      window.removeEventListener("resize", finish);
      window.removeEventListener("scroll", finish);
      media.removeEventListener("change", finish);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [visible]);

  if (!visible) return null;
  return <div ref={overlay} className="home-intro" role="dialog" tabIndex={-1} aria-modal="true" aria-label={t("Giới thiệu FarmChain")} aria-describedby="home-intro-description" onKeyDown={event => {
    if (event.key === "Escape") dismiss.current();
    if (event.key === "Tab") { event.preventDefault(); overlay.current?.focus(); }
  }}>
    <div className="home-intro-scene" aria-hidden="true"><div className="home-intro-photo"/><div className="home-intro-shade"/><div className="home-intro-progress"><span/></div></div>
    <div className="home-intro-brand" aria-hidden="true"><BrandLogo/></div>
    <p id="home-intro-description" className="home-intro-tagline">{t(FARMCHAIN_DESCRIPTION)}</p>
  </div>;
}
