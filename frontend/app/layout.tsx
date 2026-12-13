import type { Metadata, Viewport } from "next";
import { Bricolage_Grotesque, Mukta, Noto_Sans_Kannada } from "next/font/google";
import "./globals.css";
import "./theme.css";
import RegisterSW from "./RegisterSW";

import DeviceShell from "./DeviceShell";
// Headings: Bricolage Grotesque (Latin). Body: Mukta, which has Latin and Devanagari (Hindi).
// Noto Sans Kannada covers Kannada. Each script falls back to the next font in the list.
const display = Bricolage_Grotesque({
  subsets: ["latin"],
  variable: "--font-display",
  display: "swap",
});

const body = Mukta({

  subsets: ["latin", "devanagari"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-body",
  display: "swap",
});

const kannada = Noto_Sans_Kannada({
  subsets: ["kannada"],
  variable: "--font-kannada",
  display: "swap",
});

export const metadata: Metadata = {
  title: "कृषिधारा | KrishiDhara",
  description:
    "AI-Powered Smart Irrigation System for Predictive Water Management and Crop Optimization.",
  applicationName: "KrishiDhara",
  manifest: "/manifest.json",
  appleWebApp: {
    capable: true,
    title: "KrishiDhara",
    statusBarStyle: "default",
  },
};

export const viewport: Viewport = {
  themeColor: "#16283c",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} ${kannada.variable}`}>
      <body><RegisterSW /><DeviceShell>{children}</DeviceShell></body>
    </html>
  );
}