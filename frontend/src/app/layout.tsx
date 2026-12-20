import type { ReactNode } from "react";
import { Providers } from "./providers";
import "./workspace.css";
import "./panels.css";
import "./incidents.css";
export const metadata = {
  title: "Relay · Incident workspace",
  description: "Read-only investigation workspace for infrastructure teams.",
};
export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className="light">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
