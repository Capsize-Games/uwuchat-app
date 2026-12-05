import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import * as path from "path";
// Reused directly from the @airunner/client dependency — these are
// Node-side build plugins, not part of the bundled app, so a plain
// relative import into the dependency's source is the normal way to
// consume them (see issue #258).
import { extensionLoaderPlugin } from "../../../client/vite-plugin-extensions";
import { metaPlugin } from "../../../client/vite-plugin-meta";
import { crossPackageResolvePlugin } from "../../../client/vite-plugin-cross-package-resolve";

process.env.AIRUNNER_PROJECT = "uwuchat";

// https://vite.dev/config/
export default defineConfig({
  envDir: path.resolve(__dirname, "../../.."),
  define: {
    "import.meta.env.VITE_DEPLOYMENT": JSON.stringify(
      process.env.VITE_DEPLOYMENT ?? "cloud",
    ),
  },
  resolve: {
    alias: {
      // Resolved through the real npm dependency link (file:), not a
      // raw relative escape — proves the product-to-engine package
      // boundary is real (issue #258).
      "@": path.resolve(__dirname, "node_modules/@airunner/client/src"),
    },
    // `@airunner/client` is consumed via a `file:` link, so a bare
    // `react` import from a framework file can resolve through the
    // dependency's own `node_modules` while the product's own files
    // resolve through the root copy. That yields two React instances
    // in one bundle, and React's dispatcher is null in the second —
    // "Cannot read properties of null (reading 'useState')". Pinning
    // react/react-dom to the project root copy collapses them to one.
    dedupe: ["react", "react-dom"],
  },
  esbuild: {
    jsx: "automatic",
    jsxImportSource: "react",
  },
  plugins: [
    crossPackageResolvePlugin(),
    react(),
    extensionLoaderPlugin(),
    metaPlugin(),
  ],
  server: {
    port: parseInt(process.env.VITE_PORT || "5175", 10),
    proxy: {
      "/api/v1": {
        target: process.env.VITE_API_PROXY_TARGET || "http://127.0.0.1:8188",
        changeOrigin: true,
        secure: false,
        ws: true,
      },
    },
  },
});
