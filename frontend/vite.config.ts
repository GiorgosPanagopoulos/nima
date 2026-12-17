import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // dev: same-origin calls, no CORS needed; IPv4 literal avoids ::1 resolution on macOS
    proxy: { "/api": process.env.NIMA_API ?? "http://127.0.0.1:8000" },
  },
});
