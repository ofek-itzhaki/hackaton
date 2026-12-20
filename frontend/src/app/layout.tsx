import type { ReactNode } from "react";
import { Providers } from "./providers";
import "./globals.css";
import { Geist } from "next/font/google";
import { cn } from "@/lib/utils";

const geist = Geist({subsets:['latin'],variable:'--font-sans'});

export const metadata = {
  title: "Relay · Incident workspace",
  description: "Read-only investigation workspace for infrastructure teams.",
};
export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={cn("light", "font-sans", geist.variable)}>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
