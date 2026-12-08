import { useSyncExternalStore } from "react";

const noop = () => () => {};

/**
 * False during server render and hydration, true afterwards. Use it to hold back values that come
 * from client-only sources (the query cache can already hold data while a later part of the page
 * is still hydrating, which would otherwise make the HTML mismatch).
 */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    noop,
    () => true,
    () => false,
  );
}
