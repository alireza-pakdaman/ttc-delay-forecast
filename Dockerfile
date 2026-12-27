FROM node:24-alpine AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
COPY tests/example.json ../tests/
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml ./
COPY ttc ttc
RUN pip install --no-cache-dir -e .
COPY --from=web /app/web/dist web/dist
ENV TTC_DATA=/data
EXPOSE 8000
CMD ["sh", "-c", "python -m ttc update || echo 'The update failed. Serving the last data.'; exec gunicorn --bind 0.0.0.0:8000 --workers 2 ttc.api:app"]
