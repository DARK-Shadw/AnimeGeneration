import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NovelAnime - Web Novel to Anime Converter",
  description:
    "Transform web novels into anime-style video episodes with AI-powered generation",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-bg-primary text-text-primary antialiased">
        {children}
      </body>
    </html>
  );
}
