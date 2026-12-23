ARG UBUNTU_VERSION="26.04"
ARG LLVM_VERSION="21"
ARG BROKKR_VERSION
ARG STAGE0_COMPILER
ARG MIDGARD_RELEASE_FLAGS

# The three stages of a release of the GNU-Ymir/bootstrap repository, from its own Dockerfile:
#   stage0  STAGE0_COMPILER (gyc or brokkr), installed from compiler.deb, builds brokkr
#   stage1  that brokkr builds midgard
#   stage2  that pair builds both again: the .deb exported
# compiler.deb and gyllir.deb are copied in from results/ by BrokkrBuilder, where upstream has
# gyllir download the compiler its [compiler] table pins. The wasm midgard is not built.
# MIDGARD_RELEASE_FLAGS is what the release midgard is built with, --release from 1.20.0 on. Up to
# 1.19.* it is empty: gyllir adds a -O3 to the one of its flags, and the brokkr of those tags refuses
# an option given twice.
FROM ubuntu:${UBUNTU_VERSION} AS toolchain

ARG LLVM_VERSION

COPY compiler.deb gyllir.deb /tmp/

# Kept in one RUN with the install - see the note in jobs/clone_gcc/Dockerfile. Installed through
# apt, so that a gyc.deb pulls the gcc-<major> it depends on.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates git binutils build-essential libgc-dev libdwarf-dev \
        libgmp-dev libmpfr-dev "llvm-${LLVM_VERSION}-dev" \
        /tmp/compiler.deb /tmp/gyllir.deb \
    && rm -f /tmp/compiler.deb /tmp/gyllir.deb \
    && rm -rf /var/lib/apt/lists/*

RUN gyllir --version

FROM toolchain AS stage0

ARG BROKKR_VERSION
ARG STAGE0_COMPILER

RUN test -n "$BROKKR_VERSION" && test -n "$STAGE0_COMPILER" || \
    (echo "the BROKKR_VERSION and STAGE0_COMPILER build-args are required" >&2 && exit 1)

WORKDIR /bootstrap
RUN git clone https://github.com/GNU-Ymir/bootstrap.git . && git checkout "${BROKKR_VERSION}"

# set-version.sh stamps the commit of the checkout into gyllir.toml.override, after the [compiler]
RUN printf '[compiler]\nbin = "%s"\n' "$STAGE0_COMPILER" > gyllir.toml.override \
    && sh tools/set-version.sh \
    && gyllir build brokkr --release \
    && tools/make-deb.sh /deb/stage0

FROM stage0 AS stage1

ARG MIDGARD_RELEASE_FLAGS

RUN dpkg -i /deb/stage0/*.deb \
    && printf '[compiler]\nbin = "brokkr"\n' > gyllir.toml.override \
    && sh tools/set-version.sh \
    && gyllir build midgard.gymidgard_release ${MIDGARD_RELEASE_FLAGS} \
    && for t in gymidgard_debug gymidgard_tests; do gyllir build "midgard.$t" || exit 1; done \
    && tools/make-deb.sh /deb/stage1 --with-midgard

FROM stage1 AS stage2

ARG MIDGARD_RELEASE_FLAGS

RUN dpkg -i /deb/stage1/*.deb \
    && rm -rf ymirc/.target brokkr/.target midgard/.target \
    && gyllir build brokkr --release \
    && gyllir build midgard.gymidgard_release ${MIDGARD_RELEASE_FLAGS} \
    && for t in gymidgard_debug gymidgard_tests; do gyllir build "midgard.$t" || exit 1; done \
    && tools/make-deb.sh /deb/release --with-midgard

FROM scratch AS export

ARG BROKKR_VERSION

COPY --from=stage2 /deb/release/brokkr_${BROKKR_VERSION}_amd64.deb /

CMD ["true"]
