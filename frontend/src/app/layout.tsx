import type { ReactNode } from "react";
import { Providers } from "./providers";
import "./globals.css";
import { Geist } from "next/font/google";
import localFont from "next/font/local";
import { cn } from "@/lib/utils";

const latin = Geist({ subsets: ["latin"], variable: "--font-latin" });
// Only the Hebrew letters of Heebo, so it changes no other text. Without the stand-in
// that next/font adds, which is Arial and would come first for every letter.
const hebrew = localFont({
  src: "../../node_modules/@fontsource-variable/heebo/files/heebo-hebrew-wght-normal.woff2",
  variable: "--font-hebrew",
  weight: "100 900",
  adjustFontFallback: false,
  declarations: [
    {
      prop: "unicode-range",
      value: "U+0307-0308,U+0590-05FF,U+200C-2010,U+20AA,U+25CC,U+FB1D-FB4F",
    },
  ],
});

export const metadata = {
  title: "Relay · Incident workspace",
  description: "Read-only investigation workspace for infrastructure teams.",
};
export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      className={cn("light", "font-sans", latin.variable, hebrew.variable)}
    >
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
