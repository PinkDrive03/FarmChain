"use client";
import { useT } from "@/components/language-provider";

import Image from "next/image";
import { useRef } from "react";
import { AnimatePresence, motion, useMotionValue, type Variants } from "motion/react";
import { useFarmMotion } from "@/components/motion-preference";

export type MascotState = "idle" | "wave" | "speak" | "thinking" | "excited" | "success" | "warning" | "error";

export type MascotVariant = "welcome" | "farmer" | "packer" | "qa" | "admin" | "buyer" | "sustainable";

export type FarmChainMascotProps = {
  state: MascotState;
  message?: string;
  size?: number;
  onClick?: () => void;
  variant?: MascotVariant;
  className?: string;
  draggable?: boolean;
};

const variantAssets: Record<MascotVariant, string> = {
  welcome: "/mascots/01_chao_mung.png",
  farmer: "/mascots/02_nong_ho_thu_hoach.png",
  packer: "/mascots/03_thu_mua_dong_goi.png",
  qa: "/mascots/04_qa_kiem_dinh.png",
  admin: "/mascots/05_admin_quan_tri.png",
  buyer: "/mascots/06_nguoi_mua_quet_qr.png",
  sustainable: "/mascots/10_ben_vung.png",
};

const stateAssets: Partial<Record<MascotState, string>> = {
  thinking: "/mascots/09_tro_ly_tu_duy.png",
  excited: "/mascots/07_hoan_thanh.png",
  success: "/mascots/07_hoan_thanh.png",
  warning: "/mascots/08_nhac_nho.png",
  error: "/mascots/08_nhac_nho.png",
};

function mascotAssetFor(state: MascotState, variant: MascotVariant) {
  return variant === "welcome" ? stateAssets[state] ?? variantAssets.welcome : variantAssets[variant];
}

const stateLabels: Record<MascotState, string> = {
  idle: "đang chờ",
  wave: "đang chào",
  speak: "đang nói",
  thinking: "đang suy nghĩ",
  excited: "đang hào hứng",
  success: "báo hoàn thành",
  warning: "đang nhắc nhở",
  error: "báo lỗi",
};

const animationVariants: Variants = {
  idle: {
    y: [0, -14, 0],
    rotate: [-2.5, 2.5, -2.5],
    scale: 1,
    transition: { duration: 3.4, repeat: Infinity, ease: "easeInOut" },
  },
  wave: {
    y: [0, -9, 0],
    rotate: [0, -9, 8, -7, 5, 0],
    scale: 1,
    transition: { duration: 1.35, repeat: Infinity, repeatDelay: 1.1, ease: "easeInOut" },
  },
  speak: {
    y: [0, -13, 0, -7, 0],
    rotate: [0, -3, 3, -1.5, 0],
    scaleX: [1, 1.03, 1, 1.02, 1],
    scaleY: [1, 0.97, 1, 0.98, 1],
    transition: { duration: 0.8, repeat: Infinity, ease: "easeInOut" },
  },
  thinking: {
    y: [0, -8, 0],
    rotate: [0, -6, 0],
    scale: [1, 1.015, 1],
    transition: { duration: 2.2, repeat: Infinity, ease: "easeInOut" },
  },
  excited: {
    y: [0, -24, 0, -13, 0],
    rotate: [0, -3, 3, -2, 0],
    scale: [1, 1.04, 0.99, 1.02, 1],
    transition: { duration: 1.05, repeat: Infinity, repeatDelay: 0.5, ease: "easeOut" },
  },
  success: {
    y: [0, -16, 0],
    rotate: [0, 2, 0],
    scale: [1, 1.055, 1],
    transition: { duration: 1.5, repeat: Infinity, repeatDelay: 0.9, ease: "easeInOut" },
  },
  warning: {
    x: [0, -3, 3, -2, 2, 0],
    y: [0, -2, 0],
    rotate: [0, -1, 1, 0],
    transition: { duration: 1.4, repeat: Infinity, repeatDelay: 1.2, ease: "easeInOut" },
  },
  error: {
    x: [0, -6, 6, -5, 5, -3, 3, 0],
    rotate: [0, -2, 2, -1.5, 1.5, 0],
    scale: [1, 0.985, 1],
    transition: { duration: 0.62, repeat: Infinity, repeatDelay: 1.5, ease: "easeInOut" },
  },
  reduced: { x: 0, y: 0, rotate: 0, scale: 1, scaleX: 1, scaleY: 1, transition: { duration: 0 } },
};

export function FarmChainMascot({
  state,
  message,
  size = 120,
  onClick,
  variant = "welcome",
  className = "",
  draggable = false,
}: FarmChainMascotProps) {
  const uiText = useT();
  const reduceMotion = useFarmMotion();
  const safeSize = Math.max(56, Math.min(size, 360));
  const asset = mascotAssetFor(state, variant);
  const dragged = useRef(false);
  const dragX = useMotionValue(0);
  const dragY = useMotionValue(0);

  const gestures = {
    drag: draggable,
    style: { x: dragX, y: dragY },
    dragConstraints: { left: -40, right: 22, top: -36, bottom: 22 },
    dragElastic: reduceMotion ? 0 : 0.22,
    dragMomentum: false,
    dragSnapToOrigin: true,
    dragTransition: { bounceStiffness: 350, bounceDamping: 18 },
    onDragEnd: () => {
      if (!reduceMotion) return;
      dragX.jump(0);
      dragY.jump(0);
    },
    whileDrag: draggable && !reduceMotion ? { scale: 1.13, rotate: -9 } : undefined,
    transition: { type: "spring", stiffness: 420, damping: 22 } as const,
    className: draggable ? "mascot-grab relative shrink-0 cursor-grab active:cursor-grabbing" : "relative shrink-0",
  };

  const artwork = (
    <motion.div
      className="mascot-artwork relative shrink-0"
      initial="reduced"
      style={{ width: safeSize, height: safeSize }}
      variants={animationVariants}
      animate={reduceMotion ? "reduced" : state}
    >
      <AnimatePresence initial={false} mode="wait">
        <motion.div
          key={asset}
          className="absolute inset-0"
          initial={reduceMotion ? false : { opacity: 0, scale: 0.96 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0, scale: 0.98 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
        >
          <Image
            src={asset}
            alt={uiText(`Mầm Mơ ${stateLabels[state]}`)}
            fill
            sizes={`${safeSize}px`}
            className="pointer-events-none select-none object-contain"
            draggable={false}
            unoptimized
          />
        </motion.div>
      </AnimatePresence>
    </motion.div>
  );

  return (
    <div className={`flex min-w-0 items-center gap-2 sm:gap-3 ${className}`}>
      {message ? (
        <div
          role="status"
          aria-live="polite"
          className="relative min-w-0 max-w-[17rem] break-words rounded-lg border border-farm-200 bg-white px-3 py-2.5 text-left text-sm leading-5 text-slate-800 after:absolute after:-right-1 after:top-1/2 after:size-2 after:-translate-y-1/2 after:rotate-45 after:border-r after:border-t after:border-farm-200 after:bg-white after:content-['']"
        >
          <span key={state} className="mascot-dialogue block">{uiText(message)}</span>
        </div>
      ) : null}

      {onClick ? (
        <motion.button
          {...gestures}
          type="button"
          data-no-press={reduceMotion ? undefined : true}
          onPointerDownCapture={() => { dragged.current = false; }}
          onDragStart={() => { dragged.current = true; }}
          onClick={(event) => {
            if (event.detail === 0 || !dragged.current) onClick();
          }}
          whileHover={reduceMotion ? undefined : { scale: 1.06, rotate: -2 }}
          whileTap={reduceMotion ? undefined : { scale: 0.9 }}
          className={`${gestures.className} rounded-2xl focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-farm-200`}
          aria-label={uiText(`Đổi lời thoại của Mầm Mơ, ${stateLabels[state]}`)}
        >
          {artwork}
        </motion.button>
      ) : draggable ? <motion.div {...gestures}>{artwork}</motion.div> : artwork}
    </div>
  );
}

