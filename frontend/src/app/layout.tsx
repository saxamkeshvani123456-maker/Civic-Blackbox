import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CIVIC BLACK BOX — Autonomous Forensic Investigation Platform",
  description:
    "Reconstruct civic events through public records, environmental observations, and reported information with cryptographic source provenance.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="bg-editorial-bg text-ivory-100 antialiased selection:bg-signal-600 selection:text-white min-h-screen">
        {children}
      </body>
    </html>
  );
}
