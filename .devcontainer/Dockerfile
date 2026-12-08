FROM mcr.microsoft.com/devcontainers/base:debian

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    xfce4 xfce4-goodies firefox-esr dbus-x11 \
    xvfb x11vnc novnc websockify \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

EXPOSE 6080
