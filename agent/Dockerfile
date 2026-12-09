FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /srv
COPY agent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agent/app ./app
COPY agent/start.sh ./start.sh
COPY schema ./schema
COPY dev/labelled/threads ./dev/labelled/threads
COPY mock-tools/app.py ./mock/app.py
COPY mock-tools/data ./mock/data
COPY --from=web /web/dist ./web/dist
EXPOSE 8000
CMD ["sh", "start.sh"]
