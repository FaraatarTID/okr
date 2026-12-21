import Fastify from "fastify";
import { pathToFileURL } from "node:url";

import { registerAuthRoutes } from "./auth-routes.js";
import { DEFAULT_BODY_LIMIT_BYTES } from "./body-limits.js";
import type { BffConfig } from "./config.js";
import { startServer } from "./lifecycle.js";
import { registerMiddleware } from "./middleware.js";
import { registerProxyRoutes } from "./proxy-routes.js";

export { DB_RESTORE_BODY_LIMIT_BYTES, DEFAULT_BODY_LIMIT_BYTES } from "./body-limits.js";

export function createServer(
  config: BffConfig,
  deps?: { fetchFn?: typeof fetch },
) {
  const app = Fastify({
    logger: {
      level: process.env.BFF_LOG_LEVEL || "info",
    },
    trustProxy: true,
    bodyLimit: DEFAULT_BODY_LIMIT_BYTES,
  });

  registerMiddleware(app, config);

  app.get("/healthz", async () => {
    return {
      status: "ok",
      service: "spa-bff",
    };
  });

  registerAuthRoutes(app, config, deps);
  registerProxyRoutes(app, config, deps);

  return app;
}

const isEntrypoint = process.argv[1]
  ? import.meta.url === pathToFileURL(process.argv[1]).href
  : false;

if (isEntrypoint) {
  void startServer(createServer);
}
