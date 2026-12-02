import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DDA Agent — Signal Intelligence Terminal",
  description: "Autonomous Forex & Gold Signal-Only Multi-Agent Operations Terminal",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-white text-slate-900 antialiased">{children}</body>
    </html>
  );
}
