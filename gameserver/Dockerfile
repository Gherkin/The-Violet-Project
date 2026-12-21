# Build stage: compile the tfs binary.
FROM ubuntu:24.04 AS build

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake \
        libluajit-5.1-dev libmysqlclient-dev \
        libboost-system-dev libboost-iostreams-dev \
        libboost-filesystem-dev libboost-date-time-dev \
        libpugixml-dev libcrypto++-dev libfmt-dev \
    && rm -rf /var/lib/apt/lists/*

COPY CMakeLists.txt /src/CMakeLists.txt
COPY cmake /src/cmake
COPY src /src/src
RUN cmake -S /src -B /build -DCMAKE_BUILD_TYPE=Release -DSKIP_GIT=ON \
    && cmake --build /build --parallel "$(nproc)"

# Test stage: run the NPC dialogue tests in both spell modes.
#   docker build --target test .
# A failing test fails the build. The default build (no --target) skips
# this stage, because the runtime stage below does not depend on it.
FROM build AS test
WORKDIR /srv/tvp
COPY data ./data
COPY config.lua.dist key.pem ./
COPY tests ./tests
RUN /build/tfs --npc-test=tests/npc/common --npc-test=tests/npc/level \
    && TVP_SPELL_REQUIREMENT_SYSTEM=magiclevel \
       /build/tfs --npc-test=tests/npc/common --npc-test=tests/npc/magiclevel

# Runtime stage: only the binary, its shared libraries and the server data.
FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        libluajit-5.1-2 libmysqlclient21 \
        libboost-system1.83.0 libboost-iostreams1.83.0 \
        libboost-filesystem1.83.0 libboost-date-time1.83.0 \
        libpugixml1v5 libcrypto++8t64 libfmt9 \
    && rm -rf /var/lib/apt/lists/*

# The server runs as this user, not as root. A fixed UID, so that the chown
# for old gamedata volumes in docker-compose.yml always names the right owner.
RUN groupadd --gid 1001 tvp \
    && useradd --uid 1001 --gid tvp --no-create-home --home-dir /srv/tvp \
        --shell /usr/sbin/nologin tvp

WORKDIR /srv/tvp
COPY --from=build /build/tfs /usr/local/bin/tfs
# The server writes into its working folder: config.lua (copied from
# config.lua.dist on first start), client_assertions.txt, data/logs,
# data/reports and everything under gamedata/. So tvp owns all of it.
COPY --chown=tvp:tvp data ./data
COPY --chown=tvp:tvp gamedata ./gamedata
COPY --chown=tvp:tvp config.lua.dist key.pem schema.sql ./
RUN chown tvp:tvp /srv/tvp

# Login, game and status ports.
EXPOSE 7171 7172

USER tvp

# The server reads config.lua, key.pem, data/ and gamedata/ from the working
# folder. If config.lua is missing it copies config.lua.dist.
CMD ["tfs"]
