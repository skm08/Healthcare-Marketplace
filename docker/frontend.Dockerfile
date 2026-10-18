FROM node:22-alpine AS dependencies
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci

FROM dependencies AS development
COPY frontend/ ./
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

FROM dependencies AS build
COPY frontend/ ./
RUN npm run build

FROM caddy:2-alpine AS production
COPY --from=build /app/dist /srv/frontend
COPY docker/Caddyfile /etc/caddy/Caddyfile
# Shared volumes retain the application's ownership even if the proxy is created first.
RUN mkdir -p /srv/static /srv/public && chown 10001:10001 /srv/static /srv/public
EXPOSE 80 443 443/udp
