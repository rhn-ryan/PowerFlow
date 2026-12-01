#!/bin/bash
set -e
echo "Installing PowerFlow sysfs helper and Polkit policy..."
sudo mkdir -p /usr/libexec
sudo install -m 755 data/powerflow-sysfs-helper /usr/libexec/powerflow-sysfs-helper
sudo install -m 644 data/org.powerflow.policy /usr/share/polkit-1/actions/org.powerflow.policy
echo "Installation complete."
