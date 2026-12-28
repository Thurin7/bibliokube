# Étape 1 (build) : Node.js minifie le JS et le CSS et prépare les polices.
FROM node:22-alpine AS build
WORKDIR /front
COPY package.json package-lock.json ./
RUN npm ci
COPY src ./src
RUN npm run build

# Étape 2 (image finale) : nginx seul, sans Node.js ni node_modules.
# Cette variante de nginx tourne sans être root (utilisateur 101).
FROM nginxinc/nginx-unprivileged:1.30-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /front/dist /usr/share/nginx/html
EXPOSE 8080
