#!/usr/bin/env bash
set -euo pipefail

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run this bootstrap script as root (for example with sudo)." >&2
  exit 1
fi

dnf update -y
dnf install -y docker git nginx amazon-cloudwatch-agent
systemctl enable --now docker
docker compose version
usermod -aG docker ec2-user

install -d -o root -g root -m 0755 /opt/hotel-booking
install -d -o root -g root -m 0750 /opt/aws/amazon-cloudwatch-agent/etc
install -o root -g root -m 0644 \
  "$(dirname "$0")/cloudwatch-agent.json" \
  /opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json
systemctl enable amazon-cloudwatch-agent
amazon-cloudwatch-agent-ctl \
  -a fetch-config \
  -m ec2 \
  -c file:/opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json \
  -s
echo "Docker and CloudWatch Agent installed. Configure the app env file, Nginx certificate, and security groups per docs/aws_documentation.md."
