"use client";
import Link from "next/link";

export default function CTASection() {
  return (
    <section className="py-24 px-4">
      <div className="max-w-4xl mx-auto text-center">
        <div className="bg-gradient-to-br from-bg-card to-bg-secondary border border-border rounded-3xl p-12 relative overflow-hidden">
          {/* Background glow */}
          <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[500px] h-[300px] bg-accent-blue/10 rounded-full blur-[100px]" />

          <div className="relative z-10">
            <h2 className="text-4xl md:text-5xl font-bold mb-4">
              Ready to Create Your{" "}
              <span className="gradient-text">Anime</span>?
            </h2>
            <p className="text-text-secondary text-lg mb-8 max-w-xl mx-auto">
              Start converting your favorite web novels into anime episodes.
              Completely free.
            </p>
            <Link
              href="/register"
              className="inline-block px-10 py-4 bg-accent-blue text-white font-semibold rounded-xl
                         hover:bg-accent-blue/90 transition-all glow-blue text-lg"
            >
              Start Creating — It&apos;s Free
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
