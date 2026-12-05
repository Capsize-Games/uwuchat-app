import { defineConfig } from "../../client/node_modules/vite/dist/node/index.js";
import react from "../../client/node_modules/@vitejs/plugin-react/dist/index.js";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const engine = resolve(__dirname, "../../../../client");
const engineModules = resolve(engine, "node_modules");

export default defineConfig({
  root: __dirname,
  base: "./",
  plugins: [react()],
  resolve: {
    alias: {
      "@": resolve(engine, "src"),
      "@uwu-composer": resolve(__dirname, "../../client/components/chat/input/ChatComposerPresentation.tsx"),
      "@uwu-model-picker": resolve(__dirname, "../../client/components/chat/input/ModelPicker.tsx"),
      "react-dom/client": resolve(engineModules, "react-dom/client.js"),
      "react-dom": resolve(engineModules, "react-dom/index.js"),
      "react/jsx-runtime": resolve(engineModules, "react/jsx-runtime.js"),
      "react/jsx-dev-runtime": resolve(engineModules, "react/jsx-dev-runtime.js"),
      "lucide-react": resolve(engineModules, "lucide-react"),
      react: resolve(engineModules, "react/index.js"),
    },
    dedupe: ["react", "react-dom"],
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    assetsDir: "assets",
    rollupOptions: {
      output: {
        entryFileNames: "assets/transcript.js",
        assetFileNames: "assets/[name][extname]",
      },
    },
  },
});
