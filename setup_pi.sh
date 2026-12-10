#!/usr/bin/env bash
# Raspberry Pi paruošimas: Python aplinka ir bibliotekos pozos demonstracijai.
set -e
sudo apt-get update
sudo apt-get install -y python3-venv python3-pip libgl1
python3 -m venv ~/pose-venv
~/pose-venv/bin/pip install --upgrade pip
~/pose-venv/bin/pip install ai-edge-litert opencv-python-headless numpy pyserial
# vartotojas turi teisę naudoti UART (/dev/serial0)
sudo usermod -aG dialout "$USER"
ls -l /dev/serial0 || echo "Įjunkite UART: sudo raspi-config -> Interface Options -> Serial Port"
