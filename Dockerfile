FROM rust:1-slim-trixie AS daemon_build
WORKDIR /

ADD musidex-daemon ./musidex-daemon

RUN cd musidex-daemon && cargo build --release --features bundled

RUN cp musidex-daemon/target/release/musidex-daemon mdx-daemon
RUN chmod 0755 ./mdx-daemon

FROM node:24-alpine AS web_build
WORKDIR /

ADD musidex-web ./musidex-web

RUN cd musidex-web && npm ci
RUN cd musidex-web && npm run build
RUN cp -r musidex-web/build web

# yt-dlp needs a JavaScript runtime to solve YouTube's challenges
FROM denoland/deno:bin AS deno

FROM debian:trixie-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip ffmpeg ca-certificates \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m pip install --no-cache-dir -U "yt-dlp[default]" --break-system-packages
COPY --from=deno /deno /usr/local/bin/deno

ADD musidex-neuralembed ./musidex-neuralembed

RUN cd musidex-neuralembed && python3 -m pip install --no-cache-dir --break-system-packages -r requirements.txt

COPY --from=daemon_build /mdx-daemon .
COPY --from=web_build /web ./web

EXPOSE 3200

CMD until ./mdx-daemon; do echo "Try again"; done
