import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AssessIQ — Command Deck",
  description: "A human-centred assessment operations console.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
