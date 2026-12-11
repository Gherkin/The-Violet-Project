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

# Runtime stage: only the binary, its shared libraries and the server data.
FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        libluajit-5.1-2 libmysqlclient21 \
        libboost-system1.83.0 libboost-iostreams1.83.0 \
        libboost-filesystem1.83.0 libboost-date-time1.83.0 \
        libpugixml1v5 libcrypto++8t64 libfmt9 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/tvp
COPY --from=build /build/tfs /usr/local/bin/tfs
COPY data ./data
COPY gamedata ./gamedata
COPY config.lua.dist key.pem schema.sql ./

# Login, game and status ports.
EXPOSE 7171 7172

# The server reads config.lua, key.pem, data/ and gamedata/ from the working
# folder. If config.lua is missing it copies config.lua.dist.
CMD ["tfs"]
