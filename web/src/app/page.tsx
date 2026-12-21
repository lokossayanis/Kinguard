import { headers } from "next/headers";
import { HeroScrub } from "@/components/landing/HeroScrub";
import { SmoothScroll } from "@/components/landing/SmoothScroll";
import { Spotlight } from "@/components/landing/Spotlight";
import { StoryScene } from "@/components/landing/StoryScene";
import { messages, pickLang } from "@/lib/i18n";
import "@/styles/landing.css";

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/** SAMU-BENIN in the ARCEP list of short numbers (June 2026), see #60. */
const SAMU = "112";

/**
 * Landing page. Everything is server-rendered and readable without JavaScript; the
 * scrubbed video, the 3D scene and the smooth scrolling are client islands on top.
 * The report button stays one tap away at every scroll position (the bar is sticky).
 */
export default async function Home({ searchParams }: Props) {
  const lang = pickLang((await searchParams).lang, (await headers()).get("accept-language"));
  const t = messages(lang);
  const l = t.landing;
  const other = lang === "fr" ? "en" : "fr";
  const [callBefore, callAfter = ""] = l.call.split("{number}");
  const report = `/report?lang=${lang}`;
  const doorHref = [report, `/dispatch?lang=${lang}`, `/fleet?lang=${lang}`];

  return (
    <main className="landing" lang={lang}>
      <SmoothScroll />
      <Spotlight />

      <header className="lnav">
        <a href={`/?lang=${lang}`} className="brand">
          <span className="brand__mark" aria-hidden="true" />
          {t.brand}
        </a>
        <nav className="lnav__links" aria-label={t.brand}>
          <a href="#how">{l.nav.how}</a>
          <a href="#doors">{l.nav.doors}</a>
        </nav>
        <div className="lnav__end">
          <a className="lnav__lang" href={`?lang=${other}`} hrefLang={other} lang={other}>
            {other.toUpperCase()}
          </a>
          <a className="btn btn--danger lnav__cta" href={report}>
            <span className="live-dot" aria-hidden="true" />
            {l.nav.report}
          </a>
        </div>
      </header>

      <HeroScrub src="/media/hero-720.mp4" srcSmall="/media/hero-480.mp4" poster="/media/hero-poster.jpg">
        <div className="hero__content">
          <p className="eyebrow rise">
            <span className="live-dot" aria-hidden="true" />
            {l.eyebrow}
          </p>
          <h1 className="hero__title">
            <span className="line"><span>{l.title[0]}</span></span>
            <span className="line"><span>{l.title[1]}</span></span>
            <span className="line line--accent"><span>{l.title[2]}</span></span>
          </h1>
          <p className="hero__lead rise">{l.lead}</p>
          <div className="hero__actions rise">
            <a className="btn btn--danger btn--xl" href={report}>
              {t.home.report}
              <span className="btn__arrow" aria-hidden="true">→</span>
            </a>
            <a className="btn btn--ghost btn--xl" href="#how">
              {l.ctaHow}
            </a>
          </div>
          <p className="hero__call rise">
            {callBefore}
            <a href={`tel:${SAMU}`}>{SAMU}</a>
            {callAfter}
          </p>
        </div>

        <ol className="hero__captions" aria-label={l.eyebrow}>
          {l.captions.map((c, i) => (
            <li key={c} className="caption" data-at={i + 1}>
              <span className="caption__n">0{i + 1}</span>
              {c}
            </li>
          ))}
        </ol>
        <div className="hero__progress" aria-hidden="true"><span /></div>
        <p className="hero__hint" aria-hidden="true">{l.scrollHint}</p>
      </HeroScrub>

      <StoryScene label={l.sceneLabel} steps={l.steps.length}>
        <div className="story__text">
          <p className="eyebrow">{l.howEyebrow}</p>
          <h2 className="story__title">{l.howTitle}</h2>
          <ol className="steps">
            {l.steps.map((s, i) => (
              <li key={s.title} className="step" data-at={i}>
                <span className="step__n">0{i + 1}</span>
                <div>
                  <h3 className="step__title">{s.title}</h3>
                  <p className="step__body">{s.body}</p>
                </div>
              </li>
            ))}
          </ol>
          <div className="story__rail" aria-hidden="true"><span /></div>
        </div>
      </StoryScene>

      <section id="doors" className="doors">
        <h2 className="doors__title" data-reveal>{l.doorsTitle}</h2>
        <div className="doors__grid">
          {l.doors.map((d, i) => (
            <a key={d.tag} href={doorHref[i]} className={`door door--${i}`} data-reveal data-spotlight>
              <span className="door__tag">{d.tag}</span>
              <h3 className="door__title">{d.title}</h3>
              <p className="door__body">{d.body}</p>
              <span className="door__cta">
                {d.cta} <span aria-hidden="true">→</span>
              </span>
            </a>
          ))}
        </div>
      </section>

      <section className="marquee" aria-label={l.doorsTitle}>
        <ul className="marquee__track">
          {[...l.principles, ...l.principles].map((p, i) => (
            <li key={`${p}-${i}`} aria-hidden={i >= l.principles.length ? true : undefined}>
              {p}
            </li>
          ))}
        </ul>
      </section>

      <section className="final">
        <div className="final__glow" aria-hidden="true" />
        <h2 className="final__title" data-reveal>{l.finalTitle}</h2>
        <p className="final__body" data-reveal>{l.finalBody}</p>
        <a className="btn btn--danger btn--xl final__cta" href={report} data-reveal>
          {t.home.report}
          <span className="btn__arrow" aria-hidden="true">→</span>
        </a>
        <p className="hero__call" data-reveal>
          {callBefore}
          <a href={`tel:${SAMU}`}>{SAMU}</a>
          {callAfter}
        </p>
      </section>

      <footer className="lfoot">
        <span className="brand">
          <span className="brand__mark" aria-hidden="true" />
          {t.brand}
        </span>
        <p>
          {l.footer} <a href={`/privacy?lang=${lang}`}>{t.privacy.link}</a>
        </p>
      </footer>
    </main>
  );
}
