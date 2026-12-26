# Frontend de GenRutas: se compila con Vite y lo sirve Nginx, que reenvía /api al backend.
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# La app llama al backend por la misma dirección (/api), así no hay que poner la IP en el código.
# GEMINI_API_KEY va vacía a propósito: lo que se compila aquí queda público en el navegador.
ENV VITE_API_URL=/api GEMINI_API_KEY=
RUN rm -f .env.local && npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
