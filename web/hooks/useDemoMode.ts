"use client";
/** 演示模式开关：持久化到 localStorage；初始值来自 NEXT_PUBLIC_DEMO_MODE。 */
import { useCallback, useSyncExternalStore } from "react";

const KEY = "baycontent:demo-mode";
const listeners = new Set<() => void>();

function read(): boolean {
  const v = window.localStorage.getItem(KEY);
  if (v === null) return process.env.NEXT_PUBLIC_DEMO_MODE === "true";
  return v === "1";
}

export function useDemoMode(): [boolean, (v: boolean) => void] {
  const subscribe = useCallback((cb: () => void) => {
    listeners.add(cb);
    return () => listeners.delete(cb);
  }, []);
  const on = useSyncExternalStore(subscribe, read, () => false);
  const set = useCallback((v: boolean) => {
    window.localStorage.setItem(KEY, v ? "1" : "0");
    listeners.forEach((l) => l());
  }, []);
  return [on, set];
}
