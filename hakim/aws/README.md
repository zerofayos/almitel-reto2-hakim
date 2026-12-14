# Bloque de Hakim en AWS (ECR + ECS) · Guía paso a paso

## Cómo queda montado

- **ECR:** 4 repositorios privados: `almitel-hakim-ldap`, `almitel-hakim-mongo`, `almitel-hakim-rocketchat` y `almitel-hakim-caddy`.
- **ECS:** un servicio `almitel-hakim` en el clúster de Gorka (`almitel-cluster`), con **una sola tarea Fargate** (2 vCPU, 4 GB) que lleva 7 contenedores:
  `openldap`, `mongo1` (puerto 27017), `mongo2` (27018), `mongo3` (27019), `mongo-init` (inicia `rs0` y crea el usuario, y luego termina), `rocketchat` y `caddy`.
- En una tarea Fargate todos los contenedores comparten la red, así que se hablan por `localhost`. En la VM lo hacían por la red Docker `almitel`. Por eso no hacen falta Cloud Map ni un balanceador.
- La tarea tiene IP pública y un grupo de seguridad propio (`almitel-hakim-sg`) que solo abre el 80 y el 443. LDAP y MongoDB no se exponen.
- La configuración va dentro de las imágenes (certificados, LDIF, keyfile, Caddyfile) y en variables de la tarea. Rocket.chat arranca ya configurado: con el admin `rcadmin`, sin asistente y con LDAP (los mismos ajustes que `configurar-ldap.py`, pero puestos con `OVERWRITE_SETTING_*`).
- **Sin disco persistente:** cada vez que la tarea arranca, todo se recrea desde cero (usuarios LDAP, replica set, Rocket.chat). Para la demo es suficiente y no gasta en EFS.
- **Coste aproximado:** unos 0,10 $ por hora encendida. Bájala a 0 con `parar.sh` cuando no la uses.

## 0. Copiar la carpeta `aws` a la VM

Descarga el zip en Windows y, desde el CMD, en la carpeta donde lo tengas:
```
scp aws-hakim.zip hakim@192.168.3.199:
```
En la VM:
```bash
sudo apt install -y unzip
unzip -o ~/aws-hakim.zip -d ~/almitel-reto2/hakim/
ls ~/almitel-reto2/hakim/aws
```

## 1. AWS CLI en la VM

```bash
sudo snap install aws-cli --classic
mkdir -p ~/.aws && printf '[default]\nregion = us-east-1\n' > ~/.aws/config
nano ~/.aws/credentials
```
En el Learner Lab, ve a **AWS Details → AWS CLI → Show**, copia el bloque `[default]` entero y pégalo en `nano`. Esas claves caducan cuando se acaba la sesión del lab: si ves `ExpiredToken`, vuelve a copiarlas.
```bash
aws sts get-caller-identity
```

## 2. Construir y subir las imágenes a ECR

```bash
cd ~/almitel-reto2/hakim
bash aws/1-subir-imagenes.sh
```
La de Rocket.chat pesa más de 1 GB y tarda. Si el internet del centro corta, vuelve a lanzar el script: lo que ya esté subido no se repite.

## 3. Desplegar en ECS

```bash
cd ~/almitel-reto2/hakim/aws
python3 generar-taskdef.py
bash 2-desplegar.sh
```
`generar-taskdef.py` pide las contraseñas y crea `taskdef.json`. Ese fichero lleva las contraseñas, así que está en `.gitignore` y no se sube.

## 4. Entrar desde Windows

Espera de 3 a 5 minutos y lanza:
```bash
bash ip.sh
```
Todos los contenedores tienen que salir `RUNNING`, menos `mongo-init`, que sale `STOPPED` con exitCode `0`.
Cambia la línea de `chat.almitel.lan` en el `hosts` de Windows por la que te da el script. Después abre `https://chat.almitel.lan` y entra con `hakim`.

## 5. Pruebas para la documentación

```bash
# Imágenes en ECR
aws ecr describe-images --repository-name almitel-hakim-ldap --query "imageDetails[].imageTags"
# Servicio y tarea en ECS
aws ecs describe-services --cluster almitel-cluster --services almitel-hakim \
  --query "services[0].[serviceName,status,runningCount,taskDefinition]"
bash ip.sh
# Replica set iniciado y usuario creado
aws logs tail /ecs/almitel-hakim --log-stream-names-prefix mongo-init
# LDAP cargó los usuarios y arrancó con TLS
aws logs tail /ecs/almitel-hakim --log-stream-names-prefix openldap | tail -20
# HTTPS con nuestra CA desde la VM (pon la IP de ip.sh)
curl -sI --cacert ~/ca-almitel/ca.crt --resolve chat.almitel.lan:443:<IP> https://chat.almitel.lan | head -3
curl -sI --resolve chat.almitel.lan:80:<IP> http://chat.almitel.lan | head -3
```
Además, en la consola: **ECS → almitel-cluster → almitel-hakim → Tasks**, **ECR → Repositories** y el login en el navegador.

## 6. Al terminar

```bash
bash ~/almitel-reto2/hakim/aws/parar.sh     # baja a 0 tareas
bash ~/almitel-reto2/hakim/aws/arrancar.sh  # para volver a levantarlo
```
Y pulsa **End Lab**. No pulses **Reset**, porque borra la cuenta entera, también lo de tus compañeros.

## 7. Subir a GitHub

```bash
cd ~/almitel-reto2
git add hakim/aws
git status        # NO debe salir taskdef.json
git commit -m "hakim: despliegue en AWS (ECR + ECS Fargate)"
git push
```

## Si algo falla

- **La tarea se para enseguida:** mira `aws ecs describe-tasks --cluster almitel-cluster --tasks $(aws ecs list-tasks --cluster almitel-cluster --service-name almitel-hakim --desired-status STOPPED --query "taskArns[0]" --output text) --query "tasks[0].[stoppedReason,containers[].[name,exitCode,reason]]"`.
- **Logs de un contenedor:** `aws logs tail /ecs/almitel-hakim --log-stream-names-prefix rocketchat --since 15m`.
- **Tras cambiar algo:** vuelve a lanzar `1-subir-imagenes.sh` si cambió una imagen, o `generar-taskdef.py` si cambió una variable. Después, `2-desplegar.sh`.
