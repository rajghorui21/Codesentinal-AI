FROM node:22-alpine AS frontend
WORKDIR /build
COPY package*.json ./
RUN npm ci
COPY index.html tsconfig.json vite.config.ts tailwind.config.cjs postcss.config.cjs ./
COPY frontend ./frontend
RUN npm run build

FROM python:3.15-slim
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --timeout 120 --retries 6 -r requirements.txt
COPY alembic.ini ./
COPY backend ./backend
COPY --from=frontend /build/dist ./dist
RUN useradd --create-home sentinel && mkdir /app/data && chown sentinel:sentinel /app/data
ENV DATABASE_URL=sqlite:////app/data/reviews.db
USER sentinel
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
