FROM mcr.microsoft.com/devcontainers/base:ubuntu-24.04

COPY hypercloud/hypercloud-gl /usr/local/bin/
COPY hypercloud/ubuntu-packages.txt /tmp/ubuntu-packages.txt
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    $(cat /tmp/ubuntu-packages.txt) && rm -rf /var/lib/apt/lists/*

# GPU devices and host driver libraries are supplied by the NVIDIA Container
# Toolkit only when the operator explicitly opts in on a GPU-capable host.
ENV NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics,display
