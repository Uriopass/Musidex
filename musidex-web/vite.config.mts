import {defineConfig} from "vite";
import react from "@vitejs/plugin-react";
import wasm from "vite-plugin-wasm";

const daemon = "http://localhost:3200";

export default defineConfig({
    plugins: [react(), wasm()],
    server: {
        port: 3000,
        proxy: {
            // must come before "/api" so websocket upgrades are matched
            "/api/metadata/ws": {
                target: daemon,
                ws: true,
                changeOrigin: true,
            },
            "/api": {
                target: daemon,
                changeOrigin: true,
            },
            "/storage": {
                target: daemon,
                changeOrigin: true,
            },
        },
    },
    build: {
        // the Dockerfile copies musidex-web/build
        outDir: "build",
        emptyOutDir: true,
        // the lazily-loaded map page bundles three.js (~630 kB)
        chunkSizeWarningLimit: 700,
    },
});
