import { useSyncExternalStore } from "react";

export type Route =
  | { page: "home" }
  | { page: "incident"; id: string; library: boolean }
  | { page: "chat"; id: string }
  | { page: "library" }
  | { page: "devices" };

export function parseRoute(hash: string): Route {
  const [page, id, sub] = hash.replace(/^#/, "").split("/");
  if (page === "library") return { page: "library" };
  if (page === "devices") return { page: "devices" };
  if (page === "chat" && id) return { page: "chat", id };
  if (page === "incident" && id)
    return { page: "incident", id, library: sub === "library" };
  return { page: "home" };
}
export const links = {
  home: "#",
  library: "#library",
  devices: "#devices",
  chat: (id: string) => "#chat/" + id,
  incident: (id: string) => "#incident/" + id,
  incidentLibrary: (id: string) => "#incident/" + id + "/library",
};
const subscribe = (notify: () => void) => {
  const changed = () => {
    // Next keeps its own copy of the address and writes it back on refresh.
    // Without this, saving a file in development drops the hash.
    history.replaceState(null, "", location.href);
    notify();
  };
  window.addEventListener("hashchange", changed);
  return () => window.removeEventListener("hashchange", changed);
};
export function useRoute(): Route {
  return parseRoute(
    useSyncExternalStore(
      subscribe,
      () => location.hash,
      () => "",
    ),
  );
}
