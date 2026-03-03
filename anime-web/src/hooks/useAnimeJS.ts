"use client";
import { useEffect, useRef } from "react";
import { animate, stagger, type AnimationParams } from "animejs";

export function useAnimeOnMount(
  selector: string,
  params: AnimationParams,
  deps: unknown[] = []
) {
  const hasRun = useRef(false);
  useEffect(() => {
    if (hasRun.current) return;
    hasRun.current = true;
    animate(selector, params);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
}

export function useStaggerReveal(selector: string, delay = 100) {
  useAnimeOnMount(selector, {
    opacity: [0, 1],
    translateY: [40, 0],
    delay: stagger(delay),
    duration: 800,
    ease: "outExpo",
  });
}
