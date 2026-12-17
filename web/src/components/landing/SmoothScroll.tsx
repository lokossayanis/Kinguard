"use client";

import { useEffect } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import "lenis/dist/lenis.css";

/**
 * Smooth scrolling (Lenis) synced with GSAP ScrollTrigger, and the reveal of every
 * `[data-reveal]` element as it enters the screen. Landing page only: the working pages
 * (report, dispatch) keep the browser's own scrolling. Off when reduced motion is asked.
 */
export function SmoothScroll() {
  useEffect(() => {
    gsap.registerPlugin(ScrollTrigger);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const targets = gsap.utils.toArray<HTMLElement>("[data-reveal]");
    if (reduced) {
      targets.forEach((el) => el.classList.add("is-in"));
      return;
    }

    document.documentElement.classList.add("has-motion");
    const lenis = new Lenis({ duration: 1.15, anchors: true, smoothWheel: true });
    lenis.on("scroll", ScrollTrigger.update);
    const tick = (time: number) => lenis.raf(time * 1000);
    gsap.ticker.add(tick);
    gsap.ticker.lagSmoothing(0);

    const batch = ScrollTrigger.batch(targets, {
      start: "top 88%",
      once: true,
      onEnter: (els) =>
        gsap.fromTo(
          els,
          { y: 40, opacity: 0, filter: "blur(6px)" },
          { y: 0, opacity: 1, filter: "blur(0px)", duration: 1, ease: "expo.out", stagger: 0.08, onComplete: () => els.forEach((el) => el.classList.add("is-in")) },
        ),
    });

    return () => {
      batch.forEach((st) => st.kill());
      gsap.ticker.remove(tick);
      lenis.destroy();
      document.documentElement.classList.remove("has-motion");
    };
  }, []);
  return null;
}
