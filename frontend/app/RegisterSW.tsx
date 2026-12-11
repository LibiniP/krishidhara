"use client";

import { useEffect } from "react";

/** Registers the service worker (needed for push notifications and the offline page). */
export default function RegisterSW() {
  useEffect(() => {
    if (typeof window !== "undefined" && "serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {
        // Notifications simply stay unavailable if registration fails.
      });
    }
  }, []);
  return null;
}
