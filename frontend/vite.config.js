import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development, /api and /media are forwarded to Django, so no CORS setup is needed.
const backend = process.env.SITELOG_API || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": backend, "/media": backend },
  },
  preview: {
    port: 4173,
    proxy: { "/api": backend, "/media": backend },
  },
});
