# Builds the tvp-api image. Build context: the backend/ folder.

# Build stage: compile the tvp-api binary.
FROM rust:1-trixie AS build
WORKDIR /src
COPY . .
RUN cargo build --release --locked -p tvp-api

# Runtime stage: only the binary. It talks plain MySQL protocol to the
# database and serves plain HTTP, so it needs no TLS libraries.
FROM debian:trixie-slim
COPY --from=build /src/target/release/tvp-api /usr/local/bin/tvp-api
USER nobody

# Settings come from the environment; see backend/README.md.
ENV TVP_API_BIND=0.0.0.0:8080
EXPOSE 8080
CMD ["tvp-api"]
