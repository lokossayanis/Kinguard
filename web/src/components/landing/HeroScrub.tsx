"use client";

import { useEffect, useRef, type ReactNode } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

const STEPS = 4; // title, then three captions

/**
 * The hero: a tall section whose sticky frame holds a background video that moves
 * forward as the page scrolls (scrubbed, never autoplayed with sound). The step number
 * goes to `data-step` for the captions. With reduced motion the video stays on its poster.
 */
export function HeroScrub({ children, src, srcSmall, poster }: { children: ReactNode; src: string; srcSmall: string; poster: string }) {
  const root = useRef<HTMLElement>(null);
  const video = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const el = root.current;
    const v = video.current;
    if (!el || !v) return;
    gsap.registerPlugin(ScrollTrigger);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let target = 0;
    let current = 0;
    let raf = 0;
    const seek = () => {
      raf = requestAnimationFrame(seek);
      if (!v.duration || reduced) return;
      current += (target - current) * 0.12;
      if (Math.abs(v.currentTime - current) > 0.02) v.currentTime = current;
    };
    raf = requestAnimationFrame(seek);

    const st = ScrollTrigger.create({
      trigger: el,
      start: "top top",
      end: "bottom bottom",
      onUpdate: (self) => {
        const p = self.progress;
        el.style.setProperty("--p", p.toFixed(4));
        // The way out: the video dives and fades while the 3D section rises over it.
        el.style.setProperty("--out", Math.min(1, Math.max(0, (p - 0.7) / 0.26)).toFixed(4));
        // Title until 12 %, then one caption per fifth of the scroll; the rest is the way out.
        el.dataset.step = String(p < 0.12 ? 0 : Math.min(STEPS - 1, 1 + Math.floor((p - 0.12) / 0.2)));
        if (v.duration) target = p * (v.duration - 0.05);
      },
    });
    return () => {
      cancelAnimationFrame(raf);
      st.kill();
    };
  }, []);

  return (
    <section ref={root} className="hero" data-step="0">
      <div className="hero__sticky">
        <video
          ref={video}
          className="hero__video"
          muted
          playsInline
          preload="auto"
          poster={poster}
          aria-hidden="true"
          tabIndex={-1}
        >
          <source src={srcSmall} type="video/mp4" media="(max-width: 40rem)" />
          <source src={src} type="video/mp4" />
        </video>
        <div className="hero__shade" aria-hidden="true" />
        {children}
      </div>
    </section>
  );
}
