#!/bin/sh
# Healthy when something is listening on port 2323 (hex 0913). Reading the
# table avoids connecting, which the game would log as a visitor.
grep -q ':0913 [0-9A-F]*:0000 0A' /proc/net/tcp
