FROM node:24-bookworm-slim AS ui
WORKDIR /src
COPY package*.json ./
RUN npm ci
COPY index.html main.tsx style.css tsconfig.json ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py market.py sample.json ./
COPY --from=ui /src/dist dist
USER 10001
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
