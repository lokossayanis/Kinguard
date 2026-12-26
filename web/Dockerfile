# KinGuard web (Next.js), for Deployxa (#29) or any container host.
#   docker build -t kinguard-web web && docker run -p 3000:3000 -e KINGUARD_API_URL=https://<api> kinguard-web
# KINGUARD_API_URL (and KINGUARD_PUBLIC_API_URL if browsers reach the API at another URL)
# are read at runtime, so one image serves any backend. Unset = demo mode.

FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# Standalone output (next.config.ts): server.js plus only the node_modules it traces, about a
# tenth of the full install. The static files and public/ are not part of it and are copied
# next to it, where server.js looks for them.
FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
COPY --from=build --chown=node:node /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
