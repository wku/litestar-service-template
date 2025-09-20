FROM alpine:latest
RUN apk add --no-cache curl bash
RUN curl -sSf https://atlasgo.sh | sh
WORKDIR /app
CMD ["atlas", "migrate", "apply", "--dir", "file:///migrations", "--url", "postgres://app:app@postgres:5432/app?sslmode=disable"]