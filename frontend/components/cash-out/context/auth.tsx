"use client";

/**
 * Public entry for the auth context.
 *
 * The implementation lives in `auth-provider.tsx`. The test preload replaces
 * this module with a `useAuth` stub; keeping the provider in its own module
 * is what lets a test exercise the real provider without that stub.
 */
export { AuthProvider, useAuth } from "./auth-provider";
export type { AuthContextValue } from "./auth-provider";
