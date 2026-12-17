"use client";

import { useEffect, useRef, type ReactNode } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import type { CityScene } from "./cityScene";

/**
 * The "how it works" section: a sticky 3D scene driven by the scroll, with the step texts
 * over it. three.js is loaded only when the section comes near the screen, so the rest
 * of the site never pays for it. Without WebGL the texts stay and the canvas hides.
 */
export function StoryScene({ children, label, steps }: { children: ReactNode; label: string; steps: number }) {
  const root = useRef<HTMLElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const el = root.current;
    const cv = canvas.current;
    if (!el || !cv) return;
    gsap.registerPlugin(ScrollTrigger);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let scene: CityScene | null = null;
    let progress = 0;
    let cancelled = false;

    const st = ScrollTrigger.create({
      trigger: el,
      start: "top top",
      end: "bottom bottom",
      onUpdate: (self) => {
        progress = self.progress;
        scene?.setProgress(progress);
        el.style.setProperty("--p", progress.toFixed(4));
        el.dataset.step = String(Math.min(steps - 1, Math.floor(progress * steps)));
      },
    });

    const load = new IntersectionObserver(
      async ([entry]) => {
        if (!entry?.isIntersecting || scene) return;
        load.disconnect();
        const { createCityScene } = await import("./cityScene");
        if (cancelled) return;
        scene = createCityScene(cv, { reducedMotion: reduced });
        if (!scene) {
          el.classList.add("story--flat");
          return;
        }
        scene.setProgress(progress);
        el.classList.add("story--live");
      },
      { rootMargin: "100% 0px" },
    );
    load.observe(el);

    // Stop drawing while the section is off screen: battery and other tabs matter.
    const vis = new IntersectionObserver(([entry]) => scene?.setActive(Boolean(entry?.isIntersecting)));
    vis.observe(el);

    return () => {
      cancelled = true;
      st.kill();
      load.disconnect();
      vis.disconnect();
      scene?.dispose();
    };
  }, [steps]);

  return (
    <section ref={root} id="how" className="story" data-step="0">
      <div className="story__sticky">
        <canvas ref={canvas} className="story__canvas" role="img" aria-label={label} />
        <div className="story__shade" aria-hidden="true" />
        {children}
      </div>
    </section>
  );
}
