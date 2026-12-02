FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build && node site/build-site.cjs /app/dist

FROM nginx:stable-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY security-headers.conf /etc/nginx/security-headers.conf
COPY cloudflare-realip.conf rate-limit-api.conf api-proxy.conf /etc/nginx/
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
