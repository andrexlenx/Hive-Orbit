import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: { chunkSizeWarningLimit: 1000 },
  server: { proxy: { "/ws": { target: "ws://127.0.0.1:8000", ws: true }, "/session": "http://127.0.0.1:8000", "/statistics": "http://127.0.0.1:8000" } },
});
