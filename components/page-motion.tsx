"use client";

import { useEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { useFarmMotion } from "@/components/motion-preference";

export function RouteMotion() {
  const pathname = usePathname();
  if (pathname === "/") return null;
  return <div key={pathname} aria-hidden="true" className="route-motion" />;
}

export function PressFeedback() {
  const reduced = useFarmMotion();
  const layer = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const surface = layer.current;
    if (reduced || !surface) return;

    const pulses = new Map<Element, Animation>();
    const handleClick = (event: MouseEvent) => {
      if (event.button !== 0 || !(event.target instanceof Element)) return;
      const target = event.target.closest("button, a[href], summary");
      if (target?.matches(":disabled, [aria-disabled=true]")) return;
      if (!target || target.hasAttribute("data-no-press") || typeof target.animate !== "function") return;

      const rect = target.getBoundingClientRect();
      const ring = document.createElement("span");
      ring.style.left = `${event.detail ? event.clientX : rect.left + rect.width / 2}px`;
      ring.style.top = `${event.detail ? event.clientY : rect.top + rect.height / 2}px`;
      ring.className = "press-ring";
      ring.addEventListener("animationend", () => ring.remove(), { once: true });
      surface.append(ring);

      pulses.get(target)?.cancel();
      const pulse = target.animate([
        { scale: ".965" },
        { scale: "1" },
      ], { duration: 155, easing: "cubic-bezier(.23,1,.32,1)" });
      pulses.set(target, pulse);
      pulse.onfinish = () => {
        if (pulses.get(target) === pulse) pulses.delete(target);
      };
    };

    function handleChange(event: Event) {
      const field = event.target;
      if (!(field instanceof HTMLSelectElement) || typeof field.animate !== "function") return;
      pulses.get(field)?.cancel();
      const pulse = field.animate([
        { boxShadow: "0 0 0 4px #91c7a7" },
        { boxShadow: "0 0 0 4px #dcf0e300" },
      ], { duration: 200, easing: "ease-out" });
      pulses.set(field, pulse);
      pulse.onfinish = () => {
        if (pulses.get(field) === pulse) pulses.delete(field);
      };
    }

    document.addEventListener("click", handleClick, true);
    document.addEventListener("change", handleChange, true);
    return () => {
      document.removeEventListener("click", handleClick, true);
      document.removeEventListener("change", handleChange, true);
      for (const pulse of pulses.values()) pulse.cancel();
      surface.replaceChildren();
    };
  }, [reduced]);

  return <div ref={layer} aria-hidden="true" className="press-layer" />;
}

export function ScrollProgress() {
  const bar = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let frame = 0;
    function update() {
      frame = 0;
      const range = document.documentElement.scrollHeight - window.innerHeight;
      const progress = range > 0 ? Math.max(0, Math.min(1, window.scrollY / range)) : 0;
      if (bar.current) bar.current.style.transform = `scaleX(${progress})`;
    }
    function scheduleUpdate() {
      if (!frame) frame = requestAnimationFrame(update);
    }
    const resize = typeof ResizeObserver === "undefined" ? undefined : new ResizeObserver(scheduleUpdate);
    resize?.observe(document.body);
    window.addEventListener("scroll", scheduleUpdate, { passive: true });
    window.addEventListener("resize", scheduleUpdate);
    update();
    return () => {
      resize?.disconnect();
      window.removeEventListener("scroll", scheduleUpdate);
      window.removeEventListener("resize", scheduleUpdate);
      cancelAnimationFrame(frame);
    };
  }, []);

  return <div ref={bar} aria-hidden="true" className="progress-track" />;
}

export function Reveal({ children, className }: { children: React.ReactNode; className?: string }) {
  const root = useRef<HTMLDivElement>(null);
  const reduced = useFarmMotion();

  useEffect(() => {
    const container = root.current;
    if (!container || reduced || typeof IntersectionObserver === "undefined") return;

    const observer = new IntersectionObserver((entries) => {
      let order = 0;
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        (entry.target as HTMLElement).style.setProperty("--reveal-delay", `${Math.min(order++, 4) * 70}ms`);
        entry.target.classList.add("reveal-in");
        observer.unobserve(entry.target);
      }
    }, { threshold: 0, rootMargin: "0px 0px -8% 0px" });
    container.querySelectorAll("[data-reveal]:not(.reveal-in)").forEach((node) => observer.observe(node));
    return () => observer.disconnect();
  }, [children, reduced]);

  return <div ref={root} className={className}>{children}</div>;
}
