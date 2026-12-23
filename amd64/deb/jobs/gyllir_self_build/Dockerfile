ARG GCC_MAJOR_VERSION="15"
ARG GYLLIR_VERSION="1.2.0"
ARG GYLLIR_VERSION_NUMBER="1.2.0"
ARG ARCH="amd64"
ARG UBUNTU_VERSION="26.04"

# From 1.2.0 onward, Gyllir is no longer built with CMake: its own Dockerfile builds it with a
# previously-released gyllir binary (`gyllir build --release`), reading a gyllir.toml manifest.
# gyc.deb and gyllir.deb (the bootstrap gyllir, one major version behind) are copied in from
# results/ by GyllirSelfBuilder rather than downloaded from GitHub releases like upstream does.
FROM ubuntu:${UBUNTU_VERSION} AS install_toolchain

ARG GCC_MAJOR_VERSION

RUN mkdir /gcc
WORKDIR /gcc

# Kept in one RUN with the install - see the note in jobs/clone_gcc/Dockerfile.
RUN apt-get update \
	&& apt-get install -y gcc-${GCC_MAJOR_VERSION} g++-${GCC_MAJOR_VERSION} patchelf libdwarf-dev libgc-dev git

COPY gyc.deb .
COPY gyllir.deb .
RUN dpkg -i gyc.deb
RUN dpkg -i gyllir.deb

RUN gyc --version
RUN gyllir -h || true

FROM install_toolchain AS build_gyllir

ARG GYLLIR_VERSION

WORKDIR /gyllir
RUN git clone https://github.com/GNU-Ymir/Gyllir.git .
RUN git fetch --all --tags
RUN git checkout "${GYLLIR_VERSION}"

# A tree pinning a [compiler] release would have the bootstrap gyllir download it: built with the
# gyc.deb installed above instead, named by the override replacing that table. The bootstrap gyllir
# reads it as `[compiler] bin` from 1.17.0 on, where it refuses the top level string it read before.
RUN if grep -q '^\[compiler\]' gyllir.toml; then \
        if dpkg --compare-versions "$(dpkg-query -W -f='${Version}' gyllir)" ge 1.17.0; then \
            printf '[compiler]\nbin = "gyc"\n' > gyllir.toml.override; \
        else \
            printf 'compiler = "gyc"\n' > gyllir.toml.override; \
        fi; \
    fi

# Only the gyllir binary that goes into the .deb is built here. Upstream's own CI is what gates a
# Gyllir release on its test suite; this pipeline packages an already-tagged release, so building
# and running gyllir.test (`gyllir test --dry`, then `./gyllir.test -sf`) only cost build time.
RUN gyllir build --release

FROM build_gyllir AS package

ARG GYLLIR_VERSION_NUMBER
ARG ARCH

RUN mkdir -p /gcc/install/usr/bin /gcc/install/etc/gyllir/res /gcc/install/etc/bash_completion.d /gcc/install/DEBIAN
RUN install -m 0755 /gyllir/gyllir /gcc/install/usr/bin/gyllir
RUN cp -r /gyllir/res/html /gyllir/res/css /gyllir/res/js /gyllir/res/ico /gcc/install/etc/gyllir/res/
RUN cp /gyllir/bash/_gyllir /gcc/install/etc/bash_completion.d/

WORKDIR /gcc/install/DEBIAN
COPY control.in /gcc/install/DEBIAN/control
RUN sed -i "s/@GYLLIR_VERSION_NUMBER@/${GYLLIR_VERSION_NUMBER}/g" /gcc/install/DEBIAN/control

WORKDIR /gcc
RUN dpkg --build install
RUN mv install.deb /gyllir_${GYLLIR_VERSION_NUMBER}_${ARCH}.deb

FROM scratch AS export

ARG GYLLIR_VERSION_NUMBER
ARG ARCH

COPY --from=package /gyllir_${GYLLIR_VERSION_NUMBER}_${ARCH}.deb /

CMD ["true"]
