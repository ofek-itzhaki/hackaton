"use client";
import dynamic from "next/dynamic";
// BoopFace registers a custom element and measures the canvas in the browser.
const Workspace = dynamic(() => import("@/features/investigation/Workspace"), {
  ssr: false,
  loading: () => <p className="loading">Opening Relay…</p>,
});
export default function Page() {
  return <Workspace />;
}
