"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { AuthGate, type AccountPage } from "./auth";
import { PublicHome } from "./brand";

function OpenWorkspace() {
  const router = useRouter();
  useEffect(() => { router.replace("/workspace/"); }, [router]);
  return <main className="route-status" role="status">Opening your workspace…</main>;
}

export function AccountEntry({ mode, landing }: { mode?: AccountPage; landing?: boolean }) {
  return <AuthGate mode={mode} landing={landing ? <PublicHome /> : undefined}><OpenWorkspace /></AuthGate>;
}
