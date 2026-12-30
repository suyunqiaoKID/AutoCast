import { defineConfig } from "vite";

const port = Number(process.env.AUTOCAST_PORT ?? "8000");
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  throw new Error("Invalid AUTOCAST_PORT");
}

export default defineConfig({
  server: {
    proxy: {
      "/api": `http://127.0.0.1:${port}`,
      "/ws": {target:`ws://127.0.0.1:${port}`, ws:true}
    }
  }
});
