import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const here = import.meta.dirname ?? process.cwd();

// The Playground is a separate static page. It runs the Python files in ../backend.
export default defineConfig({
  root: `${here}/src/playground`,
  publicDir: `${here}/.playground`,
  base: "./",
  plugins: [react()],
  worker: { format: "es" },
  build: {
    outDir: `${here}/dist-playground`,
    emptyOutDir: true,
    target: "es2022",
    modulePreload: { polyfill: false },
    assetsInlineLimit: 0,
  },
  server: { port: 5174, fs: { allow: [`${here}/..`] } },
  preview: { port: 4174 },
});
