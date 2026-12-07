import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { Suspense } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { TickerProvider } from "@/context/TickerContext";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "IDX Stock Market Intelligence System",
  description: "Sistem Analisis & Intelijen Pasar Saham Bursa Efek Indonesia (IDX/BEI)",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="id" className={`dark ${inter.variable} ${jetbrainsMono.variable}`}>
      <body className="min-h-screen bg-canvas font-sans text-slate-50 antialiased">
        <Suspense
          fallback={
            <div className="flex min-h-screen items-center justify-center text-xs text-slate-400">
              Memuat aplikasi...
            </div>
          }
        >
          <TickerProvider>
            <AppShell>{children}</AppShell>
          </TickerProvider>
        </Suspense>
      </body>
    </html>
  );
}
