import { defineConfig, type PluginOption } from "vite";
import react from "@vitejs/plugin-react";
import * as fs from "fs";
import { createRequire } from "module";
import * as path from "path";
import { pathToFileURL } from "url";

const require = createRequire(import.meta.url);

function resolveAirunnerClientRoot(): string {
  const envRoot = process.env.AIRUNNER_CLIENT_ROOT?.trim();
  if (envRoot) {
    return path.resolve(envRoot);
  }
  try {
    const pkgPath = require.resolve("@airunner/client/package.json", {
      paths: [__dirname],
    });
    return path.dirname(pkgPath);
  } catch {
    const monorepoCandidate = path.resolve(__dirname, "../../../client");
    if (fs.existsSync(monorepoCandidate)) {
      return monorepoCandidate;
    }
    throw new Error(
      "Cannot locate @airunner/client. Install @airunner/client or set AIRUNNER_CLIENT_ROOT.",
    );
  }
}

function resolveExtensionsRoot(): string | null {
  const envRoot = process.env.AIRUNNER_EXTENSIONS_ROOT?.trim();
  if (envRoot) {
    return path.resolve(envRoot);
  }
  try {
    const pkgPath = require.resolve("@airunner/extensions/package.json", {
      paths: [__dirname],
    });
    return path.dirname(pkgPath);
  } catch {
    const monorepoCandidate = path.resolve(__dirname, "../../../extensions");
    return fs.existsSync(monorepoCandidate) ? monorepoCandidate : null;
  }
}

async function loadOptionalPlugin(
  clientRoot: string,
  moduleName: string,
  exportName: string,
): Promise<PluginOption | null> {
  for (const ext of [".ts", ".mts", ".js", ".mjs", ""]) {
    const candidate = path.join(clientRoot, `${moduleName}${ext}`);
    if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
      const mod = await import(pathToFileURL(candidate).href);
      if (typeof mod[exportName] === "function") {
        return mod[exportName]();
      }
    }
  }
  return null;
}

process.env.AIRUNNER_PROJECT = "uwuchat";

// https://vite.dev/config/
export default defineConfig(async () => {
  const clientRoot = resolveAirunnerClientRoot();
  const extensionsRoot = resolveExtensionsRoot();
  const envDir = process.env.AIRUNNER_ENV_DIR?.trim()
    ? path.resolve(process.env.AIRUNNER_ENV_DIR.trim())
    : fs.existsSync(path.resolve(__dirname, "../../../.env"))
      ? path.resolve(__dirname, "../../..")
      : path.resolve(__dirname, "..");

  const optionalPlugins = (
    await Promise.all([
      loadOptionalPlugin(
        clientRoot,
        "vite-plugin-cross-package-resolve",
        "crossPackageResolvePlugin",
      ),
      loadOptionalPlugin(
        clientRoot,
        "vite-plugin-extensions",
        "extensionLoaderPlugin",
      ),
      loadOptionalPlugin(clientRoot, "vite-plugin-meta", "metaPlugin"),
    ])
  ).filter((p): p is PluginOption => p !== null);

  return {
    envDir,
    define: {
      "import.meta.env.VITE_DEPLOYMENT": JSON.stringify(
        process.env.VITE_DEPLOYMENT ?? "cloud",
      ),
    },
    resolve: {
      alias: {
        "@": path.join(clientRoot, "src"),
        "@airunner/client": clientRoot,
        ...(extensionsRoot ? { "@extensions": extensionsRoot } : {}),
      },
      dedupe: ["react", "react-dom"],
    },
    esbuild: {
      jsx: "automatic",
      jsxImportSource: "react",
    },
    plugins: [...optionalPlugins, react()],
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
  };
});
