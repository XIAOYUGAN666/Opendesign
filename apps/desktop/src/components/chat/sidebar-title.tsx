"use client";

import { useEffect, useRef, type ReactNode } from "react";
import styles from "./sidebar-title.module.css";

// Shared by workspace and conversation rows; shadcn retains the controls.
export function SidebarTitle({
  children,
  rowSelector,
}: {
  children: ReactNode;
  rowSelector?: string;
}) {
  const viewportRef = useRef<HTMLSpanElement>(null);
  const textRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const viewport = viewportRef.current!;
    const text = textRef.current!;
    const row = viewport.closest(rowSelector ?? '[data-sidebar="menu-item"]');
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    let animation: Animation | undefined;
    let engaged = false;

    function reset() {
      animation?.cancel();
      animation = undefined;
      text.style.transform = "";
      viewport.dataset.phase = "idle";
    }

    function measure() {
      reset();
      viewport.dataset.overflow = String(
        text.scrollWidth > viewport.clientWidth,
      );
      if (engaged) read();
    }

    function read() {
      engaged = true;
      if (viewport.dataset.phase !== "idle") return;
      const distance = Math.max(0, text.scrollWidth - viewport.clientWidth);
      if (!distance || reduced.matches || !text.animate) {
        text.style.transform = `translateX(-${distance}px)`;
        viewport.dataset.phase = "complete";
        return;
      }
      viewport.dataset.phase = "reading";
      // 40 px/s for the reading pass, then brake over at most 24 px.
      // The final curve starts at the same speed and settles at zero.
      const brake = Math.min(24, distance);
      const cruiseMs = ((distance - brake) / 40) * 1000;
      const brakeMs = (brake / 40) * 2000;
      const duration = cruiseMs + brakeMs;
      animation = text.animate(
        [
          { transform: "translateX(0)", offset: 0 },
          {
            transform: `translateX(-${distance - brake}px)`,
            offset: cruiseMs / duration,
            easing: "cubic-bezier(0.33, 0.66, 0.67, 1)",
          },
          { transform: `translateX(-${distance}px)`, offset: 1 },
        ],
        { duration, easing: "linear", fill: "forwards" },
      );
      animation.onfinish = () => {
        viewport.dataset.phase = "complete";
      };
    }

    function leave() {
      engaged = false;
      reset();
    }

    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(viewport);
    observer.observe(text);
    const trigger = rowSelector ? (row ?? viewport) : viewport;
    const exit = row ?? viewport;
    trigger.addEventListener("pointerenter", read);
    exit.addEventListener("pointerleave", leave);
    reduced.addEventListener("change", measure);
    return () => {
      animation?.cancel();
      observer.disconnect();
      trigger.removeEventListener("pointerenter", read);
      exit.removeEventListener("pointerleave", leave);
      reduced.removeEventListener("change", measure);
    };
  }, [children, rowSelector]);

  return (
    <span
      ref={viewportRef}
      className={styles.viewport}
      data-sidebar-title=""
      data-phase="idle"
    >
      <span ref={textRef} className={styles.text}>
        {children}
      </span>
    </span>
  );
}
