// Builds the frontend for the packaged app without changing the normal
// development setup: it reuses code/frontend/vite.config.js and only makes the
// app call the API on the same address it was loaded from.
import { fileURLToPath } from "node:url";
import base from "../code/frontend/vite.config.js";

const frontend = fileURLToPath(new URL("../code/frontend/", import.meta.url));

export default {
  ...base,
  root: frontend,
  define: { ...(base.define ?? {}), "import.meta.env.VITE_API_URL": JSON.stringify("") },
  build: {
    ...(base.build ?? {}),
    outDir: fileURLToPath(new URL("./build/frontend/", import.meta.url)),
    emptyOutDir: true,
  },
};
