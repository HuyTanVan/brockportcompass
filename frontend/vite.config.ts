import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: 5173,
    // File-change events don't propagate into Docker containers from Windows/macOS bind mounts.
    watch: process.env.VITE_USE_POLLING === "true" ? { usePolling: true } : undefined,
  },
  test: {
    environment: "jsdom",
  },
});
