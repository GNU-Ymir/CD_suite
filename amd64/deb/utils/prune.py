#!/usr/bin/env python3

"""Reclaims the disk a stage leaves in the docker daemon once its .deb is in results/, as the nuke
of ~/actions-runner/runners.sh does: the build cache of every buildx builder, the stopped
containers, every image but the gcc_clone ones each gyc stage starts from, and the state volumes of
the builders already gone. Daemon-wide, so what other projects left goes too. A step that fails is
reported and the others still run."""

import shutil
import subprocess

import docker

KEPT_IMAGES = "gyc:gcc_clone_"


def step(msg: str, action) -> bool:
    try:
        action()
        print(f"docker: {msg}")
        return True
    except (docker.errors.APIError, subprocess.CalledProcessError, OSError) as e:
        print(f"docker: {msg} -- FAILED ({e})")
        return False


def builders() -> list[str]:
    """The buildx builders, without the node lines indented under each one."""
    out = subprocess.run(["docker", "buildx", "ls"], capture_output=True, text=True)
    if out.returncode != 0:
        return []
    names = set()
    for line in out.stdout.splitlines()[1:]:
        fields = line.split()
        if fields and not fields[0].startswith("\\_"):
            names.add(fields[0].rstrip("*"))
    return sorted(names)


def remove_images(client):
    """Every image but the gcc_clone ones, by tag so that an image of several tags goes too, the
    untagged parents going with them. One a container still uses is left."""
    for image in client.images.list():
        if any(t.startswith(KEPT_IMAGES) for t in image.tags):
            continue
        for ref in image.tags or [image.id]:
            try:
                client.images.remove(ref)
            except docker.errors.APIError:
                pass
    client.images.prune(filters={"dangling": True})


def nuke():
    client = docker.from_env()
    before = shutil.disk_usage(".").free

    for builder in builders():
        step(f"{builder}: build cache pruned", lambda b=builder: subprocess.run(
            ["docker", "buildx", "prune", "--builder", b, "-a", "-f"], check=True, capture_output=True))
    # Containers first: an image a stopped container points at is in use, and is not removed.
    step("stopped containers removed", client.containers.prune)
    step(f"images removed, but {KEPT_IMAGES}*", lambda: remove_images(client))
    for volume in client.volumes.list(filters={"dangling": True, "name": "buildx_buildkit_"}):
        step(f"volume {volume.name} removed", volume.remove)

    freed = shutil.disk_usage(".").free - before
    if freed > 0:
        print(f"freed {freed / 1e9:.1f} GB")
