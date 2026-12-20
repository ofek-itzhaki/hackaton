import { useSyncExternalStore } from "react";

export type Route =
  | { page: "home" }
  | { page: "datacenter"; id: string }
  | { page: "incident"; id: string; library: boolean }
  | { page: "library" };

export function parseRoute(hash: string): Route {
  const [page, id, sub] = hash.replace(/^#/, "").split("/");
  if (page === "library") return { page: "library" };
  if (page === "dc" && id) return { page: "datacenter", id };
  if (page === "incident" && id)
    return { page: "incident", id, library: sub === "library" };
  return { page: "home" };
}
export const links = {
  home: "#",
  library: "#library",
  datacenter: (id: string) => "#dc/" + id,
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
