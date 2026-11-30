#!/bin/bash
set -e
echo "Installing TuxArmory sysfs helper and Polkit policy..."
sudo mkdir -p /usr/libexec
sudo install -m 755 data/tux-armory-sysfs-helper /usr/libexec/tux-armory-sysfs-helper
sudo install -m 644 data/org.tuxarmory.policy /usr/share/polkit-1/actions/org.tuxarmory.policy
echo "Installation complete."
