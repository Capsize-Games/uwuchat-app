/**
 * Type declarations for the `virtual:extensions` Vite virtual module.
 *
 * Mirrors `client/src/types/extensions.d.ts` (the framework source of
 * truth): this project's `tsconfig.app.json` only includes this
 * directory, so the framework declaration is not in this program.
 * The actual module is generated at build time by
 * `client/vite-plugin-extensions.ts`.
 */
declare module "virtual:extensions" {
  import type { FC, ReactNode } from "react";

  /** JSX elements to render as children of the root `<Routes>`. */
  export const extensionRouteElements: ReactNode[];

  /** Provider components registered by enabled extensions. */
  export const extensionProviders: FC<{ children: ReactNode }>[];

  /** ReactNode(s) rendered at the bottom of the left icon bar. */
  export const extensionBottomBarItems: ReactNode;

  /**
   * Returns extra HTTP headers that extensions want added to outgoing
   * requests. Returns an empty object when no extension provides any.
   */
  export function getRequestHeaders(): Record<string, string>;
}
