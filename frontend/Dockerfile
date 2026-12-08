FROM node:24-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ENV BACKEND_URL=http://backend:8000
RUN npm run build
RUN chown -R node:node /app
EXPOSE 3000
USER node
CMD ["npm","start"]
