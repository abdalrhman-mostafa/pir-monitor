# ESP32 PIR Motion Monitor

ESP32 GPIO 27 publishes motion and status to Mosquitto. A Python exporter
exposes Prometheus metrics; Grafana displays motion, device status, message age,
and hourly event counts. Terraform provisions AWS, and Jenkins builds, scans,
publishes, and deploys the exporter.

## Important security notes

- Never commit `.env`, `secrets.h`, Mosquitto `passwd`, Terraform state, or
  `.tfvars`. Copy the supplied examples and provide real values locally.
- A Wi-Fi password was previously present in the firmware file. Rotate it,
  even though the current sketch now reads ignored `secrets.h`.
- The public Grafana URL uses CloudFront's AWS-provided hostname and HTTPS from
  the browser to CloudFront. CloudFront-to-ALB origin traffic is HTTP, and the
  ALB accepts requests only from CloudFront's origin-facing network. Use a
  custom domain and ACM certificate for end-to-end TLS before handling
  sensitive data.
- CloudFront and an internet-facing ALB have ongoing AWS costs. Review the
  estimate in AWS Pricing Calculator before applying.

## Requirements

- WSL2 with Docker Desktop, WSL integration enabled, and Docker Compose v2.
- Arduino IDE or CLI with ESP32 board support and PubSubClient.
- Terraform 1.10+, AWS CLI credentials with permission to provision the
  resources, and an SSH key pair.
- Jenkins with Docker, AWS CLI, Trivy, SSH Agent, AWS Credentials Binding, and
  Workspace Cleanup plugins.

## Local test (WSL2 + Docker)

From WSL, enable Docker Desktop integration for the distro. Mosquitto needs a
password file whose password matches the exporter and ESP32 configuration:

```bash
cd deploy
cp .env.example .env
```

Edit `.env` and set unique `MQTT_PASS` and `GRAFANA_PASS` values. Generate the
broker password file; enter the same MQTT password when prompted:

```bash
docker run --rm -it --user 0 -v "$PWD:/mosquitto/config" eclipse-mosquitto:2 \
  mosquitto_passwd -c /mosquitto/config/passwd esp32
sudo chown 1883:1883 passwd
sudo chmod 600 passwd
```

Start the local stack; Compose automatically merges `docker-compose.override.yml`:

```bash
docker compose --env-file .env up --build -d
```

- Grafana: `http://localhost:3000` (user `admin`, password from `GRAFANA_PASS`)
- Prometheus: `http://localhost:9090`
- Exporter metrics: `http://localhost:8000/metrics`

Run Python lint and unit tests in Docker (no host Python venv package needed):

```bash
cd ../exporter
docker run --rm -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$PWD:/work" -w /work python:3.12-slim sh -c \
  'pip install --disable-pip-version-check -r requirements.txt flake8 pytest &&
   flake8 app.py test_app.py --max-line-length=100 &&
   pytest -q -p no:cacheprovider'
```

For an ESP32 on the LAN, copy
`firmware/pir_mqtt/secrets.example.h` to the ignored `secrets.h`, then set the
Wi-Fi name/password, MQTT host reachable from the device, MQTT password, and
unique device ID. With WSL2, LAN devices can often reach Docker Desktop's
published ports; with Docker Engine installed only inside WSL, configure
Windows port forwarding/firewall rules or run the broker on a LAN-reachable
host. Restrict MQTT access to the trusted home network.

## Terraform and AWS URL

Use the AWS CLI profile/role that should own the resources and confirm the
account before provisioning:

```bash
aws sts get-caller-identity
cd terraform
```

Create a globally unique, private S3 bucket for state. Example (replace the
bucket name with a unique value):

```bash
aws s3api create-bucket --bucket YOUR-UNIQUE-STATE-BUCKET \
  --region eu-north-1 \
  --create-bucket-configuration LocationConstraint=eu-north-1
aws s3api put-public-access-block --bucket YOUR-UNIQUE-STATE-BUCKET \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-versioning --bucket YOUR-UNIQUE-STATE-BUCKET \
  --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket YOUR-UNIQUE-STATE-BUCKET \
  --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
```

Configure local-only Terraform inputs and the backend:

```bash
test -f terraform.tfvars || cp terraform.tfvars.example terraform.tfvars
test -f backend.hcl || cp backend.hcl.example backend.hcl
```

Edit `terraform.tfvars` with real public IPs in `/32` form and the SSH key path.
Edit `backend.hcl` with the bucket name. This configuration reuses the default
VPC and subnets, consistent with the existing EC2 instance. If an
existing local Terraform state should be preserved, migrate it with
`terraform init -migrate-state -backend-config=backend.hcl`; on a fresh setup
run `terraform init -reconfigure -backend-config=backend.hcl`.

This workspace already has local state and variables for existing EC2/EIP/ECR
resources. Preserve them; do not delete or overwrite them. Review `terraform
plan` carefully and do not apply if it proposes replacing the EC2 instance or
Elastic IP unexpectedly.

```bash
terraform fmt -recursive
terraform validate
terraform plan
terraform apply
terraform output
```

The apply provisions/reuses EC2/EIP, ECR, SSM/ECR-pull IAM permissions, an
ALB, and CloudFront. CloudFront may take several minutes to deploy. Get the
AWS-provided Grafana HTTPS URL with:

```bash
terraform output -raw grafana_url
```

The ALB does not accept direct public requests; its security group permits the
CloudFront origin-facing prefix list. MQTT is limited to `device_cidr`, and SSH
is limited to `admin_cidr` plus optional `jenkins_cidr`.

## One-time server setup

Wait for EC2 user-data to finish, then connect using the EIP from
`terraform output -raw server_ip`. Create the server's private environment file
with matching secrets and the CloudFront URL:

```bash
ssh ubuntu@"$(terraform output -raw server_ip)"
sudo install -o ubuntu -g ubuntu -m 600 /dev/null /opt/pir/.env
nano /opt/pir/.env
```

Add these entries to `/opt/pir/.env` (substitute real values; do not commit):

```dotenv
MQTT_PASS=the-same-long-random-password-used-in-mosquitto-passwd
GRAFANA_PASS=a-different-long-random-password
GRAFANA_ROOT_URL=https://YOUR-DISTRIBUTION.cloudfront.net/
GRAFANA_COOKIE_SECURE=true
```

Generate the Mosquitto password file on the server and enter the same MQTT
password:

```bash
sudo docker run --rm -it --user 0 -v /opt/pir:/mosquitto/config eclipse-mosquitto:2 \
  mosquitto_passwd -c /mosquitto/config/passwd esp32
sudo chown 1883:1883 /opt/pir/passwd
sudo chmod 600 /opt/pir/passwd
```

For Jenkins SSH deployment, add the Jenkins controller/agent public key to the
Ubuntu user's `authorized_keys`, or use the matching key pair created for
Terraform. Ensure the Jenkins public IP is in `jenkins_cidr`. The instance role
provides ECR pull access; no AWS keys belong on the EC2 host.

## Jenkins setup and first deploy

1. Install/configure Docker, AWS CLI, Trivy, and the Jenkins plugins
   listed above on the agent.
2. Ensure the Jenkins agent can access Docker, then add AWS credentials with ID
   `aws-ecr` and SSH private-key credentials with ID `server-ssh`.
3. Configure a multibranch pipeline for this repository so `when { branch
   'main' }` works. The deploy stage explicitly uses only
   `docker-compose.yml` (never the local override) and does not overwrite
   server `.env` or `passwd`.
4. On a main-branch build, set `AWS_ACCOUNT_ID` to the account portion of
   `terraform output -raw ecr_registry`, and `SERVER_IP` to
   `terraform output -raw server_ip`.
5. Run the build. It lints/tests, builds, scans with Trivy, pushes to ECR, then
   deploys using SSH and `docker compose pull` / `up -d`.

## End-to-end test

1. Confirm Grafana loads at the `grafana_url` output and sign in with the
   configured admin password.
2. Configure `secrets.h` on the ESP32 with the EC2 EIP as `MQTT_HOST`, the
   matching broker credentials, and the correct device ID. Upload and open
   Serial Monitor at 115200 baud.
3. Trigger the PIR and verify `pir_motion_state`, `pir_motion_events_total`,
   `pir_last_seen_timestamp_seconds`, and `pir_device_online` in Grafana or
   Prometheus.
4. Disconnect the device to verify offline status, then leave it silent for
   over two minutes to check the Prometheus alert rules. Prometheus evaluates
   the rules; notification delivery requires separately configuring an
   Alertmanager receiver.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Mosquitto exits or denies connections | Missing `passwd`, or MQTT password differs | Generate `passwd` with `mosquitto_passwd`; align `.env` and firmware secrets |
| Exporter cannot connect to broker | Wrong broker hostname/credentials, or broker startup/network issue | Check `docker compose logs mosquitto exporter`; confirm `MQTT_HOST`, `MQTT_PASS`, and broker user |
| No exporter metrics | Exporter container is stopped or the local compose override was omitted | Use the default local Compose file discovery and inspect exporter logs |
| Grafana shows no metrics | Prometheus cannot scrape exporter | Check `http://localhost:9090/targets` locally and inspect Prometheus logs |
| Jenkins lint stage fails | Python dependencies or source style issue | Run the documented venv install, flake8, and pytest commands |
| Jenkins cannot push to ECR | Wrong `aws-ecr` credential/account/region or missing ECR permissions | Verify the credential and account ID match Terraform output |
| Jenkins SSH/deploy fails | Missing server IP/key or Jenkins source IP not allowed | Set `SERVER_IP`, configure `server-ssh`, add `jenkins_cidr`, and verify `/opt/pir/.env` exists |
| Grafana URL returns 502/503 | CloudFront/ALB still deploying or target unhealthy | Wait for distribution deployment; check target health and `docker compose ps` on EC2 |
| Device cannot reach MQTT over WSL2 | WSL/Docker port is not LAN-forwarded or AWS ingress CIDR is wrong | Configure Windows forwarding/firewall and set `device_cidr` to the home public IP |
| Device remains online after disconnect | MQTT Last Will not received or exporter unavailable | Check Mosquitto logs, LWT topic, MQTT connection, and exporter status metric |
