"use client";
import { useEffect, useRef } from "react";
import { animate, stagger } from "animejs";
import { BookOpen, Sparkles, Film, Volume2 } from "lucide-react";

const features = [
  {
    icon: BookOpen,
    title: "Paste Any Novel",
    description:
      "Search, paste a URL, upload a PDF, or drop in raw text. We support all major web novel sources.",
    color: "text-accent-blue",
  },
  {
    icon: Sparkles,
    title: "AI Scene Parsing",
    description:
      "Our AI director reads the story and creates a professional anime storyboard with shots, camera angles, and pacing.",
    color: "text-accent-purple",
  },
  {
    icon: Film,
    title: "Anime Generation",
    description:
      "State-of-the-art image models generate consistent character art. Ken Burns animation brings every frame to life.",
    color: "text-accent-coral",
  },
  {
    icon: Volume2,
    title: "Full Voice Acting",
    description:
      "Each character gets a unique voice with emotional expression. Narration, dialogue, inner thoughts — all voiced.",
    color: "text-accent-cyan",
  },
];

export default function FeaturesSection() {
  const sectionRef = useRef<HTMLDivElement>(null);
  const hasAnimated = useRef(false);

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && !hasAnimated.current) {
          hasAnimated.current = true;
          animate(".feature-card", {
            opacity: [0, 1],
            translateY: [50, 0],
            delay: stagger(120),
            duration: 800,
            ease: "outExpo",
          });
        }
      },
      { threshold: 0.2 }
    );

    if (sectionRef.current) observer.observe(sectionRef.current);
    return () => observer.disconnect();
  }, []);

  return (
    <section
      ref={sectionRef}
      id="features"
      className="py-24 px-4 max-w-6xl mx-auto"
    >
      <h2 className="text-4xl md:text-5xl font-bold text-center mb-4">
        How It <span className="gradient-text">Works</span>
      </h2>
      <p className="text-text-secondary text-center mb-16 text-lg max-w-2xl mx-auto">
        From text to anime in four simple steps
      </p>

      <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
        {features.map((feature, i) => (
          <div
            key={feature.title}
            className="feature-card opacity-0 bg-bg-card border border-border rounded-2xl p-6
                       hover:border-accent-blue/30 hover:bg-bg-card-hover transition-all duration-300
                       hover:-translate-y-1 group"
          >
            <div className="flex items-center gap-3 mb-4">
              <span className="text-text-muted font-mono text-sm">
                0{i + 1}
              </span>
              <feature.icon className={`w-6 h-6 ${feature.color}`} />
            </div>
            <h3 className="text-lg font-semibold mb-2 group-hover:text-accent-blue transition-colors">
              {feature.title}
            </h3>
            <p className="text-text-secondary text-sm leading-relaxed">
              {feature.description}
            </p>
          </div>
        ))}
      </div>
    </section>
  );
}
