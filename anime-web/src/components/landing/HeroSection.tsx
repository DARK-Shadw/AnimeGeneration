"use client";
import { useEffect, useRef } from "react";
import { animate, stagger } from "animejs";
import Link from "next/link";
import ParticleField from "./ParticleField";

export default function HeroSection() {
  const titleRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    animate(".hero-word", {
      opacity: [0, 1],
      translateY: [60, 0],
      rotateX: [90, 0],
      delay: stagger(120, { start: 300 }),
      duration: 1000,
      ease: "outExpo",
    });

    animate(".hero-subtitle", {
      opacity: [0, 1],
      translateY: [20, 0],
      delay: 1200,
      duration: 800,
      ease: "outExpo",
    });

    animate(".hero-cta", {
      opacity: [0, 1],
      translateY: [30, 0],
      scale: [0.9, 1],
      delay: stagger(150, { start: 1600 }),
      duration: 600,
      ease: "outBack",
    });
  }, []);

  const titleWords = ["Transform", "Novels", "Into", "Anime"];

  return (
    <section className="relative min-h-screen flex items-center justify-center overflow-hidden">
      <ParticleField />

      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-bg-primary z-[1]" />
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[600px] bg-accent-blue/5 rounded-full blur-[120px] z-0" />
      <div className="absolute bottom-20 right-20 w-[400px] h-[400px] bg-accent-purple/5 rounded-full blur-[100px] z-0" />

      <div className="relative z-10 text-center px-4 max-w-5xl mx-auto">
        <h1
          ref={titleRef}
          className="text-6xl md:text-8xl font-black tracking-tight mb-6"
          style={{ perspective: "1000px" }}
        >
          {titleWords.map((word, i) => (
            <span
              key={word}
              className="hero-word inline-block opacity-0 mx-2"
              style={{
                color: i === 3 ? undefined : "inherit",
                background:
                  i === 3
                    ? "linear-gradient(135deg, #F47521, #FFB347, #EF4444)"
                    : undefined,
                WebkitBackgroundClip: i === 3 ? "text" : undefined,
                WebkitTextFillColor: i === 3 ? "transparent" : undefined,
              }}
            >
              {word}
            </span>
          ))}
        </h1>

        <p className="hero-subtitle opacity-0 text-xl md:text-2xl text-text-secondary max-w-2xl mx-auto mb-10">
          Paste any web novel chapter and watch it come to life as a
          fully-voiced, animated anime episode — powered by AI.
        </p>

        <div className="flex gap-4 justify-center flex-wrap">
          <Link
            href="/register"
            className="hero-cta opacity-0 px-8 py-4 bg-accent-blue text-white font-semibold rounded-xl
                       hover:bg-accent-blue/90 transition-all glow-blue text-lg"
          >
            Get Started Free
          </Link>
          <Link
            href="#features"
            className="hero-cta opacity-0 px-8 py-4 border border-border text-text-primary font-semibold
                       rounded-xl hover:border-accent-blue/50 hover:bg-bg-card transition-all text-lg"
          >
            See How It Works
          </Link>
        </div>
      </div>
    </section>
  );
}
