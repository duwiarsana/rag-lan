FROM node:18-alpine
WORKDIR /app
COPY package.json package-lock.json* .npmrc* ./
RUN npm install || true
COPY . .
EXPOSE 3000
CMD ["npm", "run", "dev"]
