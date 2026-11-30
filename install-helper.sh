#!/bin/bash
set -e
echo "Installing TuxArmory sysfs helper and Polkit policy..."
sudo mkdir -p /usr/libexec
sudo install -m 755 data/lynx-piq-sysfs-helper /usr/libexec/lynx-piq-sysfs-helper
sudo install -m 644 data/org.lynxpiq.policy /usr/share/polkit-1/actions/org.lynxpiq.policy
echo "Installation complete."
