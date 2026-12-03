"use client";

import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { motion, useIsPresent } from "motion/react";
import { useFarmMotion } from "@/components/motion-preference";

export function ModalFrame({
  titleId,
  onClose,
  children,
  wide = false,
}: {
  titleId: string;
  onClose?: () => void;
  children: React.ReactNode;
  wide?: boolean;
}) {
  const reduce = useFarmMotion();
  const present = useIsPresent();
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const previous = document.activeElement;
    panel.current?.focus({ preventScroll: true });
    return () => {
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus({ preventScroll: true });
    };
  }, []);

  return createPortal(
    <motion.div
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose?.();
        if (event.key !== "Tab" || !panel.current) return;

        const fields = Array.from(panel.current.querySelectorAll<HTMLElement>(
          "button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), a[href]",
        ));
        const first = fields[0];
        const last = fields.at(-1);
        const focused = document.activeElement;

        if (!first || !last) {
          event.preventDefault();
        } else if (event.shiftKey && (focused === first || !fields.includes(focused as HTMLElement))) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && (focused === last || !fields.includes(focused as HTMLElement))) {
          event.preventDefault();
          first.focus();
        }
      }}
      initial={reduce ? false : { opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: reduce ? 0 : 0.26 }}
      className={`fixed inset-0 z-[80] flex items-end justify-center bg-farm-700/30 backdrop-blur-[2px] sm:items-center sm:p-5 ${present ? "" : "pointer-events-none"}`}
    >
      <div aria-hidden="true" className="absolute inset-0" onClick={onClose} />
      <motion.div
        ref={panel}
        tabIndex={-1}
        initial={reduce ? false : { y: 46, scale: 0.955 }}
        animate={{ y: 0, scale: 1 }}
        exit={reduce ? { y: 0, scale: 1 } : { y: 30, scale: 0.975, transition: { duration: 0.23, ease: "easeIn" } }}
        transition={reduce ? { duration: 0 } : { type: "spring", stiffness: 335, damping: 26 }}
        className={`relative max-h-[94dvh] w-full overflow-y-auto rounded-t-2xl border-t-4 border-farm-700 bg-white p-5 shadow-float outline-none sm:rounded-2xl sm:p-7 ${wide ? "sm:max-w-xl" : "sm:max-w-lg"}`}
      >
        {children}
      </motion.div>
    </motion.div>,
    document.body,
  );
}
