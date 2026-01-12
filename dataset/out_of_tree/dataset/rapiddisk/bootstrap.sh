#!/bin/bash
set -e
modprobe dm_mod 2>/dev/null || true
insmod rapiddisk.ko
insmod rapiddisk-cache.ko
