"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useFarmMotion } from "@/components/motion-preference";
import {
  FarmChainMascot,
  type MascotState,
  type MascotVariant,
} from "@/components/mascot/farmchain-mascot";

type DashboardMascotProps = {
  variant: MascotVariant;
  messages: string[];
  size?: number;
  restingState?: MascotState;
};

export function DashboardMascot({
  variant,
  messages,
  size = 100,
  restingState = "idle",
}: DashboardMascotProps) {
  const [messageIndex, setMessageIndex] = useState(0);
  const [state, setState] = useState<MascotState>(restingState);
  const resetTimerRef = useRef<number | null>(null);
  const reduceMotion = useFarmMotion();

  const advance = useCallback(() => {
    if (!messages.length) return;
    setMessageIndex((index) => (index + 1) % messages.length);
    setState("speak");
    if (resetTimerRef.current !== null) window.clearTimeout(resetTimerRef.current);
    resetTimerRef.current = window.setTimeout(() => setState(restingState), 1250);
  }, [messages.length, restingState]);

  useEffect(() => {
    const timer = messages.length > 1 && !reduceMotion
      ? window.setInterval(advance, 7200)
      : undefined;
    return () => {
      window.clearInterval(timer);
      if (resetTimerRef.current !== null) window.clearTimeout(resetTimerRef.current);
    };
  }, [advance, messages.length, reduceMotion]);

  useEffect(() => {
    setMessageIndex(0);
    setState(restingState);
  }, [restingState, variant]);

  return (
    <FarmChainMascot
      state={state}
      variant={variant}
      message={messages[messageIndex] ?? ""}
      size={size}
      onClick={advance}
      draggable
    />
  );
}
