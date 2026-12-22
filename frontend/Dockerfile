# ---- build ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG VITE_INSTITUTION="RV College of Engineering"
ARG VITE_DEPARTMENT="Department of MCA"
ENV VITE_INSTITUTION=$VITE_INSTITUTION VITE_DEPARTMENT=$VITE_DEPARTMENT
RUN npm run build

# ---- serve ----
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=15s --timeout=5s CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
