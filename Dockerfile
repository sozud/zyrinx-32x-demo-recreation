# Everything that builds and tests this project, so that nothing has to be installed. The project itself stays outside:
#   docker build -t demo32x .
#   docker run --rm -v "$PWD":/src demo32x make rom        (or make sound, or sh tools/ci.sh: what GitHub runs)
# The result is in build/. To look at the show itself, build it on your own computer: README.md
FROM --platform=linux/amd64 debian:trixie
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
        ca-certificates curl ffmpeg gcc git libc6-dev libgl1 libsdl3-dev make pkg-config python3-venv \
        gcc-sh-elf binutils-sh-elf gcc-m68k-linux-gnu binutils-m68k-linux-gnu > /dev/null && rm -rf /var/lib/apt/lists/*
RUN curl -sSfL -o /tmp/f.tar.gz https://github.com/tildearrow/furnace/releases/download/v0.6.8.3/furnace-0.6.8.3-linux-x86_64.tar.gz \
    && echo "298a4e30bbdfe5ad88ed7f3bd90bd657a3f0b2e6e7dfc2091663dda71424d555  /tmp/f.tar.gz" | sha256sum -c - \
    && mkdir /opt/furnace && tar -xzf /tmp/f.tar.gz -C /opt/furnace && ln -s "$(find /opt/furnace -type f -name furnace | head -1)" /usr/local/bin/furnace && rm /tmp/f.tar.gz
COPY tools/requirements.txt /tmp/requirements.txt
RUN python3 -m venv /opt/python && /opt/python/bin/pip install -q --no-cache-dir -r /tmp/requirements.txt && git config --system --add safe.directory /src
# go before config.mk, but not before a local.mk
ENV PYTHON=/opt/python/bin/python FURNACE=furnace SEGA_SH=sh-elf- SEGA_M68=m68k-linux-gnu-
WORKDIR /src
