#!/usr/bin/env python3

from dataclasses import dataclass


@dataclass(frozen=True)
class GycVersions:
    """The independent version knobs that go into compiling one gyc stage.

    - compiler: host gcc-N/g++-N (apt package) actually invoked to compile the tree.
    - target: upstream GCC release ref the ymir frontend is merged into/targets
      (may be a full point release like "15.2.1" or a bare major like "15").
    - ymir: gymir frontend (binding plugin) git tag, also used as the produced
      package's version label.
    - bootstrap: GNU-Ymir/bootstrap repo git tag.
    - midgard: yruntime/midgard stdlib git tag bundled into the produced gyc.
    - bootstrap_midgard: yruntime/midgard git tag whose runtime ymir1 is linked against - the std
      the bootstrap (ymirc) source pins in its gyllir.toml, named YMIR_BOOTSTRAP_MIDGARD_VERSION
      in gymir's own YMIR_VERSION from gymir 1.7.0 on. Built from source with the previous
      stage's gyc when the previous gyc.deb does not already carry it. None for earlier tags,
      which link either the archive gyllir builds next to libymirc.a or the midgard the previous
      gyc.deb bundles.
    """
    compiler: str
    target: str
    ymir: str
    bootstrap: str
    midgard: str
    bootstrap_midgard: str | None = None

    @property
    def compiler_major(self) -> str:
        return self.compiler.split(".")[0]

    @property
    def target_major(self) -> str:
        return self.target.split(".")[0]


@dataclass(frozen=True)
class GyllirSpec:
    """Args for the GyllirBuilder that follows a stage's gyc build.

    prev_gyllir: set from gyllir 1.2.0 onward, where Gyllir builds itself (utils.gyllir.
    GyllirSelfBuilder, jobs/gyllir_self_build) instead of using CMake (utils.gyllir.GyllirBuilder,
    jobs/gyllir_build) - the identifier (e.g. "1.1.0") of the already-built gyllir .deb in
    results/ used to compile this one. Leave None for the CMake-built versions before 1.2.0.
    """
    gyc: str
    compile_with: str
    gyllir_version: str
    ubuntu_version: str
    prev_gyllir: str | None = None


@dataclass(frozen=True)
class CxxStage:
    """The from-scratch cxx_version stage (utils.cxx.CxxBuilder)."""
    target: str
    compiler: str
    ubuntu_version: str
    gyllir: GyllirSpec | None = None


@dataclass(frozen=True)
class BootstrapStage:
    """A bootstrap_vX.Y stage (utils.bootstrap.VxxBuilder), built on a previous gyc/gyllir."""
    prev_gyc: str
    prev_gyllir: str
    versions: GycVersions
    ubuntu_version: str
    gyllir: GyllirSpec | None = None


@dataclass(frozen=True)
class BrokkrStage:
    """A brokkr_vX.Y.Z stage (utils.brokkr.BrokkrBuilder): a GNU-Ymir/bootstrap tag built in the
    three stages of its release (jobs/brokkr_build): stage0 builds brokkr, which builds midgard,
    and that pair builds both again.

    - version: the bootstrap tag, the version of the produced brokkr_<version>_amd64.deb.
    - stage0: the .deb of results/ the first stage builds with, named without its _amd64.deb: a
      gyc ("gyc-15_1.18.0") or an earlier brokkr ("brokkr_1.19.2"). The tag's
      .github/scripts/stage0-version.sh says which.
    - prev_gyllir: the gyllir .deb of results/ driving the build (the tag's GYLLIR_VERSION).
    - llvm: the LLVM major brokkr is built against (the tag's LLVM_VERSION).
    - gyllir: when the tag's GYLLIR_VERSION is not already built by an earlier stage, the gyllir
      built first, in this stage, from a gyc of results/ (see GyllirSpec).
    - midgard_release: whether the release midgard is built --release, as the tag's Dockerfile does
      from 1.20.0 on. False up to 1.19.*, whose brokkr refuses the -O3 gyllir then gives twice.
    """
    version: str
    stage0: str
    prev_gyllir: str
    llvm: str
    ubuntu_version: str
    gyllir: GyllirSpec | None = None
    midgard_release: bool = True

    @property
    def stage0_compiler(self) -> str:
        return "gyc" if self.stage0.startswith("gyc-") else "brokkr"


# Ubuntu base image is picked per GCC major: 13.x needs ubuntu 24.04 (ubuntu 26.04's libs are
# too new to build/run gcc-13 against), 15.x uses ubuntu 26.04.
UBUNTU_FOR_GCC13 = "24.04"
UBUNTU_FOR_GCC15 = "26.04"

# The global version matrix: one entry per ymir_versions key config.yaml can select, in dependency
# order. Enable a stage in config.yaml only once everything it depends on already has a .deb
# sitting in results/ (see CLAUDE.md's "The version chain").
STAGES: dict[str, CxxStage | BootstrapStage | BrokkrStage] = {
    "cxx_version": CxxStage (
        # target gcc-13, compiled with gcc-13, both on ubuntu 24.04
        target="13",
        compiler="13",
        ubuntu_version=UBUNTU_FOR_GCC13,
        gyllir=GyllirSpec (gyc="13_cxx", compile_with="13", gyllir_version="cxx", ubuntu_version=UBUNTU_FOR_GCC13),
    ),
    "bootstrap_v0.1": BootstrapStage (
        # target gcc-13, compiled with gcc-13, both on ubuntu 24.04
        prev_gyc="13_cxx",
        prev_gyllir="cxx",
        versions=GycVersions (compiler="13", target="13", ymir="0.1.0", bootstrap="0.1.0", midgard="0.1.0"),
        ubuntu_version=UBUNTU_FOR_GCC13,
        gyllir=GyllirSpec (gyc="13_0.1.0", compile_with="13", gyllir_version="0.1.0", ubuntu_version=UBUNTU_FOR_GCC13),
    ),
    "bootstrap_v1.0": BootstrapStage (
        # target gcc-13, compiled with gcc-13, both on ubuntu 24.04
        prev_gyc="13_0.1.0",
        prev_gyllir="0.1.0",
        versions=GycVersions (compiler="13", target="13", ymir="1.0.0", bootstrap="1.0.0", midgard="1.0.0"),
        ubuntu_version=UBUNTU_FOR_GCC13,
        gyllir=GyllirSpec (gyc="13_1.0.0", compile_with="13", gyllir_version="1.0.0", ubuntu_version=UBUNTU_FOR_GCC13),
    ),
    "bootstrap_v1.1": BootstrapStage (
        # target gcc-15, but still compiled with gcc-13 (single ubuntu axis picks the compiler's
        # ubuntu here, since that's what fetch_gcc_version/configure/make need)
        prev_gyc="13_1.0.0",
        prev_gyllir="1.0.0",
        versions=GycVersions (compiler="13", target="15", ymir="1.1.0", bootstrap="1.1.0", midgard="1.1.0"),
        ubuntu_version=UBUNTU_FOR_GCC13,
        # install_gyc here installs the just-built gcc-15-targeted deb, so it needs the target's
        # ubuntu (26.04), not the compiler's (24.04) used to build it above.
        gyllir=GyllirSpec (gyc="15_1.1.0", compile_with="15", gyllir_version="1.1.0", ubuntu_version=UBUNTU_FOR_GCC15),
    ),
    "bootstrap_v1.1.1": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04
        prev_gyc="15_1.1.0",
        prev_gyllir="1.1.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.1.0", bootstrap="1.1.1", midgard="1.1.1"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # gyllir 1.2.0 is self-built (see GyllirSpec.prev_gyllir) against the previous stage'self
        # released 1.1.0 gyllir.
        gyllir=GyllirSpec (gyc="15_1.1.1", compile_with="15", gyllir_version="1.2.0", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.1.0"),
    ),
    "bootstrap_v1.2.3": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04
        prev_gyc="15_1.1.1",
        prev_gyllir="1.1.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.2.3", bootstrap="1.2.3", midgard="1.2.1"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        gyllir=GyllirSpec (gyc="15_1.2.3", compile_with="15", gyllir_version="1.3.1", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.2.0"),
    ),
    "bootstrap_v1.3.2": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04
        prev_gyc="15_1.2.3",
        prev_gyllir="1.3.1",
        versions=GycVersions (compiler="15", target="15", ymir="1.3.2", bootstrap="1.3.2", midgard="1.3.0"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        gyllir=GyllirSpec(gyc="15_1.3.2", compile_with="15", gyllir_version="1.5.1", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.3.1"),
    ),
    "bootstrap_v1.4.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04
        prev_gyc="15_1.3.2",
        prev_gyllir="1.5.1",
        versions=GycVersions (compiler="15", target="15", ymir="1.4.0", bootstrap="1.4.0", midgard="1.3.6"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        gyllir=GyllirSpec(gyc="15_1.4.0", compile_with="15", gyllir_version="1.7.0", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.5.1"),
    ),
    "bootstrap_v1.5.3": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04
        prev_gyc="15_1.4.0",
        prev_gyllir="1.7.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.5.3", bootstrap="1.5.3", midgard="1.6.0"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        gyllir=GyllirSpec(gyc="15_1.5.3", compile_with="15", gyllir_version="1.8.0", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.7.0"),
    ),
    "bootstrap_v1.6.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. ymir1 links
        # -lgymidgard-debug_1.6, the midgard gyc 1.5.3's .deb already bundles.
        prev_gyc="15_1.5.3",
        prev_gyllir="1.8.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.6.0", bootstrap="1.6.0", midgard="1.8.0"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # No gyllir release after 1.8.0 (already built by bootstrap_v1.5.3).
    ),
    "bootstrap_v1.7.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.7.0 pins std
        # 1.9.0, which ymir1 links, but gyc 1.6.0's .deb only carries midgard 1.8 - so 1.9.0 is
        # built with it first (see GycVersions.bootstrap_midgard).
        prev_gyc="15_1.6.0",
        prev_gyllir="1.8.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.7.0", bootstrap="1.7.0", midgard="1.10.0", bootstrap_midgard="1.9.0"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # No gyllir release after 1.8.0 (already built by bootstrap_v1.5.3).
    ),
    "bootstrap_v1.8.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.8.0 pins std
        # 1.11.0, which ymir1 links, but gyc 1.7.0's .deb only carries midgard 1.10 - so 1.11.0
        # is built with it first (see GycVersions.bootstrap_midgard).
        prev_gyc="15_1.7.0",
        prev_gyllir="1.8.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.8.0", bootstrap="1.8.0", midgard="1.12.0", bootstrap_midgard="1.11.0"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # No gyllir release after 1.8.0 (already built by bootstrap_v1.5.3).
    ),
    "bootstrap_v1.9.1": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.9.1 pins std
        # 1.12.0, which ymir1 links and gyc 1.8.0's .deb already bundles - nothing to build first.
        prev_gyc="15_1.8.0",
        prev_gyllir="1.8.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.9.1", bootstrap="1.9.1", midgard="1.14.0"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # No gyllir release after 1.8.0 (already built by bootstrap_v1.5.3).
    ),
    "bootstrap_v1.10.4": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.10.4 pins std
        # 1.16.6, which ymir1 links, but gyc 1.9.1's .deb only carries midgard 1.14 - so 1.16.6 is
        # built with it first (see GycVersions.bootstrap_midgard).
        prev_gyc="15_1.9.1",
        prev_gyllir="1.8.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.10.4", bootstrap="1.10.4", midgard="1.16.9", bootstrap_midgard="1.16.6"),
        ubuntu_version=UBUNTU_FOR_GCC15,
    ),
    "bootstrap_v1.11.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.11.0 pins std
        # 1.16.9, which ymir1 links and gyc 1.10.4's .deb already bundles - nothing to build first.
        prev_gyc="15_1.10.4",
        prev_gyllir="1.8.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.11.0", bootstrap="1.11.0", midgard="1.17.0"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        gyllir=GyllirSpec(gyc="15_1.11.0", compile_with="15", gyllir_version="1.10.0", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.8.0"),
    ),
    "bootstrap_v1.12.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.12.0 pins std
        # 1.17.0, which ymir1 links and gyc 1.11.0's .deb already bundles - nothing to build first.
        prev_gyc="15_1.11.0",
        prev_gyllir="1.10.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.12.0", bootstrap="1.12.0", midgard="3.1.1"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        gyllir=GyllirSpec(gyc="15_1.12.0", compile_with="15", gyllir_version="1.11.0", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.10.0"),
    ),
    "bootstrap_v1.13.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.13.0 pins std
        # 3.1.0, which ymir1 links and gyc 1.12.0's .deb already bundles - nothing to build first.
        prev_gyc="15_1.12.0",
        prev_gyllir="1.11.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.13.0", bootstrap="1.13.0", midgard="3.2.1"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # No gyllir release after 1.11.0 (already built by bootstrap_v1.12.0).
    ),
    "bootstrap_v1.14.4": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.14.4 pins std
        # 3.2.0, which ymir1 links and gyc 1.13.0's .deb already bundles - nothing to build first.
        prev_gyc="15_1.13.0",
        prev_gyllir="1.11.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.14.4", bootstrap="1.14.4", midgard="4.1.1"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        gyllir=GyllirSpec(gyc="15_1.14.4", compile_with="15", gyllir_version="1.15.0", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.11.0"),
    ),
    "bootstrap_v1.15.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.15.0 pins std
        # 4.1.1, which ymir1 links and gyc 1.14.4's .deb already bundles - nothing to build first.
        prev_gyc="15_1.14.4",
        prev_gyllir="1.15.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.15.0", bootstrap="1.15.0", midgard="4.2.0"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # No gyllir release after 1.15.0 (already built by bootstrap_v1.14.4).
    ),
    "bootstrap_v1.16.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.16.0 pins std
        # 4.3.0, which ymir1 links, but gyc 1.15.0's .deb only carries midgard 4.2 - so 4.3.0 is
        # built with it first (see GycVersions.bootstrap_midgard).
        prev_gyc="15_1.15.0",
        prev_gyllir="1.15.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.16.0", bootstrap="1.16.0", midgard="4.3.1", bootstrap_midgard="4.3.0"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # No gyllir release after 1.15.0 (already built by bootstrap_v1.14.4).
    ),
    "bootstrap_v1.17.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.17.0 pins std
        # 4.4.1, which ymir1 links, but gyc 1.16.0's .deb only carries midgard 4.3 - so 4.4.1 is
        # built with it first (see GycVersions.bootstrap_midgard).
        prev_gyc="15_1.16.0",
        prev_gyllir="1.15.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.17.0", bootstrap="1.17.0", midgard="4.4.2", bootstrap_midgard="4.4.1"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # No gyllir release after 1.15.0 (already built by bootstrap_v1.14.4).
    ),
    "bootstrap_v1.18.0": BootstrapStage (
        # target gcc-15, compiled with gcc-15, both on ubuntu 26.04. bootstrap 1.18.0 pins std
        # 4.4.3, which ymir1 links and gyc 1.17.0's .deb already bundles - nothing to build first.
        prev_gyc="15_1.17.0",
        prev_gyllir="1.15.0",
        versions=GycVersions (compiler="15", target="15", ymir="1.18.0", bootstrap="1.18.0", midgard="4.4.4"),
        ubuntu_version=UBUNTU_FOR_GCC15,
        # gyllir 1.18.1, the one the brokkr releases build with, pins brokkr 1.18.0 as its compiler:
        # built with this gyc instead (see jobs/gyllir_self_build).
        gyllir=GyllirSpec(gyc="15_1.18.0", compile_with="15", gyllir_version="1.18.1", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.15.0"),
    ),
    "brokkr_v1.19.2": BrokkrStage (
        # the first stage of every 1.19.* release builds with gyc 1.18.0, the 1.18.* brokkr being
        # skipped as the 1.(N-1).* patches of the gyc chain are.
        version="1.19.2",
        stage0="gyc-15_1.18.0",
        prev_gyllir="1.18.1",
        llvm="21",
        ubuntu_version=UBUNTU_FOR_GCC15,
        midgard_release=False,
    ),
    "brokkr_v1.20.0": BrokkrStage (
        # stage0 is the last 1.19.* brokkr (stage0-version.sh). The tag's GYLLIR_VERSION 1.20.1 pins
        # brokkr 1.19.1 as its compiler: built with gyc 1.18.0 instead, like the 1.18.1 gyllir above,
        # and driven by the bootstrap gyllir 1.18.1 (see jobs/gyllir_self_build).
        version="1.20.0",
        stage0="brokkr_1.19.2",
        prev_gyllir="1.20.1",
        llvm="21",
        ubuntu_version=UBUNTU_FOR_GCC15,
        gyllir=GyllirSpec(gyc="15_1.18.0", compile_with="15", gyllir_version="1.20.1", ubuntu_version=UBUNTU_FOR_GCC15, prev_gyllir="1.18.1"),
    ),
}
