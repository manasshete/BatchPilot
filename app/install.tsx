"use client";

import { useEffect } from "react";

export function Install() {
  useEffect(() => {
    if ("serviceWorker" in navigator && process.env.NODE_ENV === "production") {
      navigator.serviceWorker.register("/sw.js").catch(error => console.warn("BatchPilot install support could not start.", error));
    }
  }, []);
  return null;
}
