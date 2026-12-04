import type { Metadata } from "next";
import "leaflet/dist/leaflet.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "AERIS",
  description: "Pantau kualitas udara, histori, dan prakiraan PM2.5 per stasiun.",
  icons: { icon: "/aeris-icon.svg" },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return <html lang="id"><body>{children}</body></html>;
}
