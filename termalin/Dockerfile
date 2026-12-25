# Verified OCI index for Termalin Agent 0.2.13; selects the target platform.
FROM ghcr.io/termalinapp/termalin-connector@sha256:899cf1bdabbba0849290027c4488b1c0507330555a414beb45c26a1ba54592fa AS connector

FROM alpine:3.23
ENV TERMALIN_CONTAINER=1
RUN apk add --no-cache ca-certificates jq su-exec
COPY --from=connector /usr/local/bin/termalin-agent /usr/local/bin/termalin-agent
COPY init.sh /usr/local/bin/init.sh
COPY helpers.sh /usr/local/bin/helpers.sh
WORKDIR /data
ENTRYPOINT ["/bin/sh", "/usr/local/bin/init.sh"]
