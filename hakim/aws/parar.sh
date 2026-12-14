#!/usr/bin/env bash
# Baja el servicio a 0 tareas para no gastar presupuesto del Learner Lab.
aws ecs update-service --region us-east-1 --cluster almitel-cluster --service almitel-hakim \
  --desired-count 0 --query "service.[serviceName,desiredCount]" --output text
