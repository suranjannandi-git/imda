# Build context is the repository root (see docker-compose.yml) so shared files are reachable.
FROM node:22-alpine AS build
WORKDIR /app
COPY shared_config.json /app/shared_config.json
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM nginx:1.27-alpine
ARG BACKEND_HOST=backend
ENV BACKEND_HOST=${BACKEND_HOST}
COPY frontend/nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/frontend/dist /usr/share/nginx/html
EXPOSE 80
