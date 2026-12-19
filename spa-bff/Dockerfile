FROM node:22-alpine@sha256:c610fcdfb1d5b4740dd70c284ed3cb16bb857e0f7166196e36a5501df7a3aa32 AS build
WORKDIR /app

COPY package*.json ./
COPY spa-bff/package*.json ./spa-bff/
COPY spa-web/package*.json ./spa-web/
# Dependencies hoist to /app/node_modules from the root workspace lockfile.
RUN npm ci --include-workspace-root --include=dev \
    && mkdir -p spa-bff/node_modules

COPY spa-bff/tsconfig.json ./spa-bff/tsconfig.json
COPY spa-bff/tsconfig.build.json ./spa-bff/tsconfig.build.json
COPY spa-bff/src ./spa-bff/src
WORKDIR /app/spa-bff
RUN npm run build
RUN cd /app && npm prune --omit=dev --workspace spa-bff \
    && mkdir -p /app/spa-bff/node_modules

FROM node:22-alpine@sha256:c610fcdfb1d5b4740dd70c284ed3cb16bb857e0f7166196e36a5501df7a3aa32
WORKDIR /app

ENV NODE_ENV=production

COPY --from=build /app/package.json ./package.json
COPY --from=build /app/spa-bff/package*.json ./spa-bff/
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/spa-bff/node_modules ./node_modules
COPY --from=build /app/spa-bff/dist ./dist

EXPOSE 3001

CMD ["node", "dist/src/server.js"]

