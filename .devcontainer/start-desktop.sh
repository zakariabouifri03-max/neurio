#!/bin/bash
Xvfb :1 -screen 0 1280x800x24 &
export DISPLAY=:1
sleep 2
dbus-launch --exit-with-session startxfce4 &
x11vnc -display :1 -forever -shared -nopw -listen localhost -rfbport 5900 &
websockify --web=/usr/share/novnc/ 6080 localhost:5900 &
