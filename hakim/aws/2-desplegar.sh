#!/usr/bin/env bash
# Registra la tarea y crea (o actualiza) el servicio almitel-hakim en almitel-cluster.
# Usa las mismas subredes que la web de Gorka y un grupo de seguridad propio (solo 80 y 443).
set -euo pipefail
cd "$(dirname "$0")"
export AWS_REGION=us-east-1
CLUSTER=almitel-cluster
SERVICIO=almitel-hakim

[ -f taskdef.json ] || python3 generar-taskdef.py
aws ecs register-task-definition --cli-input-json file://taskdef.json \
  --query "taskDefinition.taskDefinitionArn" --output text

SUBREDES=$(aws ecs describe-services --cluster $CLUSTER --services almitel-web \
  --query "services[0].networkConfiguration.awsvpcConfiguration.subnets" --output text | tr '\t' ',')
VPC=$(aws ec2 describe-subnets --subnet-ids ${SUBREDES//,/ } --query "Subnets[0].VpcId" --output text)

SG=$(aws ec2 describe-security-groups --filters Name=group-name,Values=almitel-hakim-sg Name=vpc-id,Values=$VPC \
  --query "SecurityGroups[0].GroupId" --output text)
if [ "$SG" = "None" ]; then
  SG=$(aws ec2 create-security-group --group-name almitel-hakim-sg --vpc-id $VPC \
    --description "Hakim: Caddy HTTP/HTTPS" --query GroupId --output text)
  aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 80  --cidr 0.0.0.0/0 >/dev/null
  aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 443 --cidr 0.0.0.0/0 >/dev/null
fi
echo "VPC $VPC, subredes $SUBREDES, grupo de seguridad $SG"

RED="awsvpcConfiguration={subnets=[$SUBREDES],securityGroups=[$SG],assignPublicIp=ENABLED}"
if aws ecs describe-services --cluster $CLUSTER --services $SERVICIO \
     --query "services[?status=='ACTIVE'].serviceName" --output text | grep -q $SERVICIO; then
  aws ecs update-service --cluster $CLUSTER --service $SERVICIO --task-definition almitel-hakim \
    --desired-count 1 --force-new-deployment --query "service.serviceName" --output text
else
  aws ecs create-service --cluster $CLUSTER --service-name $SERVICIO --task-definition almitel-hakim \
    --desired-count 1 --launch-type FARGATE --network-configuration "$RED" \
    --query "service.serviceName" --output text
fi
echo "Servicio lanzado. En 3-5 minutos ejecuta ./ip.sh para ver la IP pública."
