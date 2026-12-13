"use client";

import { ClerkProvider } from "@clerk/react";
import type { ReactNode } from "react";

// Clerk's React SDK runs entirely in the browser, which is what a static export needs.
// (@clerk/nextjs's provider uses Server Actions, which `output: "export"` cannot build.)
// The publishable key is public by design and is baked in at build time. The secret key is
// never needed: this site has no server.
const publishableKey = process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;

export function Providers({ children }: { children: ReactNode }) {
  if (!publishableKey) {
    throw new Error("Set NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY in web/.env.local (see .env.local.example).");
  }
  return <ClerkProvider publishableKey={publishableKey}>{children}</ClerkProvider>;
}
