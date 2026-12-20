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
RUN npm run build && npm prune --omit=dev

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000
COPY --from=build --chown=node:node /app/package.json ./
COPY --from=build --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/.next ./.next
COPY --from=build --chown=node:node /app/public ./public
COPY --from=build --chown=node:node /app/next.config.ts ./
USER node
EXPOSE 3000
CMD ["sh", "-c", "exec npx next start -H 0.0.0.0 -p ${PORT}"]
