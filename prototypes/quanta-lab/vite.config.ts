import { defineConfig } from "vite";

// Relative assets so Tauri can embed ../dist without a dev server, and a
// conservative WebKit-compatible build target for the target WebKitGTK webview.
export default defineConfig({
  base: "./",
  build: {
    target: "es2020",
    outDir: "dist",
    emptyOutDir: true,
  },
});
