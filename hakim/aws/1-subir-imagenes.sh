#!/usr/bin/env bash
# Construye las 4 imágenes del bloque de Hakim y las sube a ECR.
# Se lanza desde ~/almitel-reto2/hakim (ahí están los certificados y el keyfile).
set -euo pipefail
cd "$(dirname "$0")/.."
REGION=us-east-1
CUENTA=$(aws sts get-caller-identity --query Account --output text)
ECR=$CUENTA.dkr.ecr.$REGION.amazonaws.com

for repo in almitel-hakim-ldap almitel-hakim-mongo almitel-hakim-rocketchat almitel-hakim-caddy; do
  aws ecr describe-repositories --repository-names "$repo" --region $REGION >/dev/null 2>&1 \
    || aws ecr create-repository --repository-name "$repo" --region $REGION >/dev/null
  echo "Repositorio ECR listo: $repo"
done

aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin "$ECR"

docker build -f aws/ldap/Dockerfile  -t "$ECR/almitel-hakim-ldap:latest"  .
docker build -f aws/mongo/Dockerfile -t "$ECR/almitel-hakim-mongo:latest" .
docker build -f aws/caddy/Dockerfile -t "$ECR/almitel-hakim-caddy:latest" .
docker pull registry.rocket.chat/rocketchat/rocket.chat:8.5.0
docker tag registry.rocket.chat/rocketchat/rocket.chat:8.5.0 "$ECR/almitel-hakim-rocketchat:8.5.0"

docker push "$ECR/almitel-hakim-ldap:latest"
docker push "$ECR/almitel-hakim-mongo:latest"
docker push "$ECR/almitel-hakim-caddy:latest"
docker push "$ECR/almitel-hakim-rocketchat:8.5.0"

aws ecr describe-images --repository-name almitel-hakim-rocketchat --region $REGION \
  --query "imageDetails[].[imageTags[0],imageSizeInBytes]" --output table
echo "Imágenes subidas a $ECR"
