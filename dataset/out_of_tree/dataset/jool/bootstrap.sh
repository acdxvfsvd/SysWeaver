#!/bin/bash
set -e

# Base translation core
insmod jool_common.ko
# NAT64 datapath
insmod jool.ko
# SIIT datapath
insmod jool_siit.ko
