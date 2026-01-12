#!/bin/bash
insmod ec_master.ko main_devices=$(cat /sys/class/net/eth0/address)
insmod ec_generic.ko
