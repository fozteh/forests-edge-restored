# Compiles on the machine's own processor, for whichever one the image is for.
FROM --platform=$BUILDPLATFORM debian:bookworm-slim AS build
ARG BUILDARCH TARGETARCH
RUN set -eu; \
  case $TARGETARCH in \
    amd64) cpu=x86_64; deb=amd64 ;; \
    arm64) cpu=aarch64; deb=arm64 ;; \
    *) echo "Unsupported processor: $TARGETARCH"; exit 1 ;; \
  esac; \
  if [ "$BUILDARCH" = "$TARGETARCH" ]; then \
    packages="binutils libc6-dev libstdc++-12-dev"; \
  else \
    packages="binutils-$(echo $cpu | tr _ -)-linux-gnu libc6-dev-$deb-cross libstdc++-12-dev-$deb-cross"; \
  fi; \
  apt-get update; \
  apt-get install -y --no-install-recommends clang make $packages; \
  rm -rf /var/lib/apt/lists/*; \
  echo "clang++ --target=$cpu-linux-gnu" > /compiler
WORKDIR /src
COPY src/ ./
RUN make -j"$(nproc)" CC="$(cat /compiler)" DEBUG=

FROM debian:bookworm-slim
RUN apt-get update \
  && apt-get install -y --no-install-recommends libstdc++6 python3-aiohttp tzdata \
  && rm -rf /var/lib/apt/lists/* \
  && useradd --uid 1000 --create-home mud \
  && mkdir /data /backups && chown mud:mud /data
COPY --from=build /src/tfe /src/daemon /opt/forests-edge/bin/
COPY world/ /opt/forests-edge/world/
COPY web/ /opt/forests-edge/web/
COPY docker/start-game.sh /opt/forests-edge/start-game.sh
COPY docker/healthcheck.sh /opt/forests-edge/healthcheck.sh
COPY docker/immortal.sh /usr/local/bin/immortal
COPY docker/backup.py /usr/local/bin/backup
COPY docker/give-item.sh /usr/local/bin/give-item
COPY docker/set-password.sh /usr/local/bin/set-password

# Inside the container the game must accept outside connections. Who can reach
# it is decided by the published port in compose.yaml.
ENV MUD_BIND=0.0.0.0 MUD_DATA=/data
USER mud
EXPOSE 2323 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD ["/opt/forests-edge/healthcheck.sh"]
CMD ["/opt/forests-edge/start-game.sh", "/data", "/opt/forests-edge/bin", "/opt/forests-edge/world"]
