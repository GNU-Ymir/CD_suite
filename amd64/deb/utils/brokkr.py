#!/usr/bin/env python3

import docker
import json
import click
import tarfile
import os
import shutil

from utils.versions import BrokkrStage


class BrokkrBuilder:
    """Builds a brokkr_vX.Y.Z stage (jobs/brokkr_build) from the compiler and the gyllir of
    results/, see BrokkrStage."""

    def __init__(self, stage: BrokkrStage):
        self.api = docker.APIClient()
        self.client = docker.from_env()
        self.stage: BrokkrStage = stage
        self.image = f"brokkr:final_{stage.version}_deb"
        self.deb = f"brokkr_{stage.version}_amd64"

    def run(self):
        self.buildBrokkr()
        self.retreiveDebFile()

    def buildBrokkr(self):
        shutil.copy(f"results/{self.stage.stage0}_amd64.deb", "jobs/brokkr_build/compiler.deb")
        shutil.copy(f"results/gyllir_{self.stage.prev_gyllir}_amd64.deb", "jobs/brokkr_build/gyllir.deb")

        generator = self.api.build(
            path="jobs/brokkr_build/",
            tag=self.image,
            rm=True,          # drop each step's container once the build succeeds
            forcerm=True,     # ... and when it fails, or every RUN step leaks one
            buildargs={
                "UBUNTU_VERSION": self.stage.ubuntu_version,
                "LLVM_VERSION": self.stage.llvm,
                "BROKKR_VERSION": self.stage.version,
                "STAGE0_COMPILER": self.stage.stage0_compiler,
                "MIDGARD_RELEASE_FLAGS": "--release" if self.stage.midgard_release else "",
            }
        )

        self.showLogs(generator)
        os.remove("jobs/brokkr_build/compiler.deb")
        os.remove("jobs/brokkr_build/gyllir.deb")

    def retreiveDebFile(self):
        container = self.client.containers.create(
            image=self.image,
            name=f"extract-brokkr-{self.stage.version}",
            command=""   # important for scratch/minimal images
        )

        print("Created container:", container.id)

        bits, stat = container.get_archive(f"/{self.deb}.deb")

        with open(f"results/{self.deb}.tar", "wb") as f:
            for chunk in bits:
                f.write(chunk)

        container.remove()

        with tarfile.open(f"results/{self.deb}.tar") as tar:
            tar.extractall("results/")
        os.remove(f"results/{self.deb}.tar")

    def showLogs(self, generator):
        while True:
            try:
                output = generator.__next__()
                json_output = json.loads(output)
                if 'stream' in json_output:
                    click.echo(json_output['stream'].strip('\n'))
                # A failed RUN ends the stream normally, with the failure reported only in this
                # field - without it the build looks like it succeeded and the next step fails
                # instead, on an image that was never tagged.
                if 'errorDetail' in json_output:
                    raise RuntimeError(json_output['errorDetail'].get('message', output))
            except StopIteration:
                click.echo("Docker image build complete.")
                break
            except ValueError:
                click.echo("Error parsing output from docker image build: %s" % output)
