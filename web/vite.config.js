import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/results.json": "http://127.0.0.1:8766",
      "/report.md": "http://127.0.0.1:8766",
      "/audio": "http://127.0.0.1:8766",
      "/health": "http://127.0.0.1:8766",
    },
  },
});
