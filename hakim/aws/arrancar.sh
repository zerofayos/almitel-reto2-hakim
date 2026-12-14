#!/usr/bin/env bash
# Vuelve a levantar el servicio (todo se recrea desde cero: LDAP, MongoDB y Rocket.chat).
aws ecs update-service --region us-east-1 --cluster almitel-cluster --service almitel-hakim \
  --desired-count 1 --query "service.[serviceName,desiredCount]" --output text
echo "En 3-5 minutos ejecuta ./ip.sh"
