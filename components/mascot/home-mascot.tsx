"use client";
import { useT } from "@/components/language-provider";

import Image from "next/image";
import { useRef } from "react";

const hop = [
  { transform: "none", offset: 0 },
  { transform: "translateY(-15px) rotate(-3deg)", offset: 0.24 },
  { transform: "none", offset: 0.48 },
  { transform: "translateY(-8px) rotate(2deg)", offset: 0.67 },
  { transform: "none", offset: 1 },
];

export function HomeMascot() {
  const uiText = useT();
  const image = useRef<HTMLImageElement>(null);
  const animation = useRef<Animation | null>(null);

  function bounce(fromClick = false) {
    const element = image.current;
    if (!element?.complete || !element.naturalWidth || typeof element.animate !== "function") return;

    animation.current?.cancel();
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      if (fromClick) animation.current = element.animate([{ opacity: 1 }, { opacity: .78 }, { opacity: 1 }], 200);
      return;
    }
    animation.current = element.animate(hop, { duration: fromClick ? 850 : 1350, easing: "ease-in-out" });
  }

  return (
    <div className="home-mascot-stage relative isolate mx-auto grid w-full max-w-[13rem] place-items-center sm:max-w-[18rem] md:max-w-[23rem]">
      <div aria-hidden="true" className="home-mascot-backdrop absolute inset-x-0 inset-y-[12%] -z-10 rounded-2xl border border-farm-200 bg-farm-100" />
      <button type="button" aria-label={uiText("Cho Mầm Mơ nhún")} data-no-press onClick={() => bounce(true)} className="home-mascot-hover w-[90%] rounded-lg">
        <Image
          ref={image}
          src="/mascots/02_nong_ho_thu_hoach_home.webp"
          alt={uiText("Mầm Mơ cùng giỏ nông sản")}
          width={336}
          height={336}
          loading="eager"
          fetchPriority="high"
          className="home-mascot-auto h-auto w-full"
          unoptimized
        />
      </button>
    </div>
  );
}
