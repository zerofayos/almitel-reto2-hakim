#!/usr/bin/env bash
# Muestra el estado de la tarea de Hakim y su IP pública (cambia cada vez que arranca).
set -euo pipefail
export AWS_REGION=us-east-1
TAREA=$(aws ecs list-tasks --cluster almitel-cluster --service-name almitel-hakim --query "taskArns[0]" --output text)
[ "$TAREA" = "None" ] && { echo "No hay ninguna tarea en marcha"; exit 1; }
aws ecs describe-tasks --cluster almitel-cluster --tasks $TAREA \
  --query "tasks[0].containers[].[name,lastStatus,healthStatus,exitCode]" --output table
ENI=$(aws ecs describe-tasks --cluster almitel-cluster --tasks $TAREA \
  --query "tasks[0].attachments[0].details[?name=='networkInterfaceId'].value" --output text)
IP=$(aws ec2 describe-network-interfaces --network-interface-ids $ENI \
  --query "NetworkInterfaces[0].Association.PublicIp" --output text)
echo "IP pública: $IP"
echo "Línea para el hosts de Windows:  $IP  chat.almitel.lan www.almitel.lan almitel.lan"
