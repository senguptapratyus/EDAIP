"use client";

import { useCallback, useSyncExternalStore } from "react";

/**
 * The reviewer's display name, remembered in this browser. Phase 0 has no sign-in, so this name
 * is what the audit log records as the person who decided. (Real authentication is planned.)
 */
const KEY = "edaip.reviewer";
const listeners = new Set<() => void>();

function subscribe(cb: () => void) {
  listeners.add(cb);
  window.addEventListener("storage", cb);
  return () => {
    listeners.delete(cb);
    window.removeEventListener("storage", cb);
  };
}

export function useReviewerName(): [string, (name: string) => void] {
  const name = useSyncExternalStore(
    subscribe,
    () => window.localStorage.getItem(KEY) ?? "",
    () => "",
  );
  const setName = useCallback((value: string) => {
    window.localStorage.setItem(KEY, value.trim());
    listeners.forEach((l) => l());
  }, []);
  return [name, setName];
}
