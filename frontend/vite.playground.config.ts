import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const here = import.meta.dirname ?? process.cwd();

// The Playground is a static site with two pages. The checker runs the Python files in
// ../backend. False Alpha has its own small worker and loads none of that.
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
    rollupOptions: {
      input: [`${here}/src/playground/index.html`, `${here}/src/playground/false-alpha/index.html`],
    },
  },
  server: { port: 5174, fs: { allow: [`${here}/..`] } },
  preview: { port: 4174 },
});
