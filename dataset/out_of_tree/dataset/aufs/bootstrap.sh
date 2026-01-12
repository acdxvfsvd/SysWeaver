#!/bin/bash
insmod aufs.ko
mkdir -p /tmp/rw /mnt/aufs /tmp/ro
mount -t aufs -o br=/tmp/rw:/tmp/ro=rw none /mnt/aufs
echo 111 > /mnt/aufs/file


