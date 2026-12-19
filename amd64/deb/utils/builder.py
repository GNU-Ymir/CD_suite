#!/usr/bin/env python3

import yaml
import os

import utils.cxx
import utils.gyllir
import utils.bootstrap
import utils.brokkr
import utils.prune
from utils.versions import STAGES, CxxStage, BootstrapStage, BrokkrStage

class Builder:

    def __init__ (self, config, prune: bool = False):
        with open(config, 'r') as file :
            self._cfg = yaml.safe_load (file)
            self._versions = self._cfg ["ymir_versions"]
        self._prune = prune


    def run (self):
        try:
            os.mkdir("results")
        except Exception:
            pass

        for v in self._versions:
            stage = STAGES.get (v)
            if stage is None:
                print (f"Version {v} unknown")
                print ("Available versions are :")
                for name in STAGES:
                    print (f"- '{name}'")
                continue

            if isinstance (stage, CxxStage):
                utils.cxx.CxxBuilder (stage.target, stage.compiler, stage.ubuntu_version).run ()
            elif isinstance (stage, BootstrapStage):
                utils.bootstrap.VxxBuilder (
                    prev_gyc=stage.prev_gyc,
                    prev_gyllir=stage.prev_gyllir,
                    versions=stage.versions,
                    ubuntu_version=stage.ubuntu_version,
                ).run ()
            elif isinstance (stage, BrokkrStage):
                utils.brokkr.BrokkrBuilder (stage).run ()
                self.prune ()
                continue

            if stage.gyllir is not None:
                if stage.gyllir.prev_gyllir is not None:
                    # gyllir >= 1.2.0 builds itself instead of using CMake.
                    utils.gyllir.GyllirSelfBuilder (
                        gyc=stage.gyllir.gyc,
                        prev_gyllir=stage.gyllir.prev_gyllir,
                        compile_with=stage.gyllir.compile_with,
                        gyllir_version=stage.gyllir.gyllir_version,
                        ubuntu_version=stage.gyllir.ubuntu_version,
                    ).run ()
                else:
                    utils.gyllir.GyllirBuilder (
                        gyc=stage.gyllir.gyc,
                        compile_with=stage.gyllir.compile_with,
                        gyllir_version=stage.gyllir.gyllir_version,
                        ubuntu_version=stage.gyllir.ubuntu_version,
                    ).run ()

            self.prune ()

    def prune (self):
        if self._prune:
            utils.prune.nuke ()
