import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { Toaster } from "@/components/ui/toaster";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Pump Paper Trader — live paper trading for the pump models",
  description:
    "Paper trading dashboard for the Binance next-day and hourly pump prediction models: daily picks, +5% limit exits, hourly watchlist, equity tracking. 100% paper money.",
  icons: { icon: "favicon.svg" },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="light">
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased bg-[#F6F6F4] text-neutral-900`}
      >
        {children}
        <Toaster />
      </body>
    </html>
  );
}
