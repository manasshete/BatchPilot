import type { Metadata, Viewport } from "next";
import { Install } from "./install";
import "./globals.css";

export const metadata: Metadata = {
  title: "BatchPilot | Operations scheduling and recovery",
  description: "Check capacity, schedule jobs with your team, and recover when a resource becomes unavailable.",
  manifest: "/manifest.webmanifest",
  appleWebApp: { capable: true, title: "BatchPilot" },
  icons: { icon: "/icon-192.png", apple: "/icon-192.png" },
};

export const viewport: Viewport = { themeColor: "#f5f7f9" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body><Install />{children}</body></html>;
}
