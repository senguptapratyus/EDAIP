# MinIO built from its open-source code (AGPL-3.0).
# Why: MinIO stopped publishing public container images (minio/minio on Docker Hub and
# quay.io/minio/minio both refuse anonymous pulls as of 2026-12). Building a pinned release tag
# keeps the stack free and reproducible. The backend only uses the S3 API, so any S3-compatible
# store can replace this service by changing EDAIP_S3_ENDPOINT.
ARG MINIO_RELEASE=RELEASE.2025-10-15T17-29-55Z

FROM golang:1.24-alpine AS build
ARG MINIO_RELEASE
ENV CGO_ENABLED=0 GOTOOLCHAIN=auto
RUN apk add --no-cache git \
    && git clone --depth 1 --branch "${MINIO_RELEASE}" https://github.com/minio/minio.git /src
WORKDIR /src
RUN go build -trimpath -ldflags "-s -w" -o /out/minio .

FROM alpine:3.20
RUN apk add --no-cache ca-certificates \
    && adduser -D -u 10002 minio \
    && mkdir -p /data && chown minio:minio /data
COPY --from=build /out/minio /usr/bin/minio
USER minio
EXPOSE 9000 9001
ENTRYPOINT ["/usr/bin/minio"]
