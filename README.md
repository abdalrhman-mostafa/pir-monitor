<div align="center">

# 🚪 ESP32 PIR Stadium Gate Motion Monitor

**Real-time motion monitoring from an ESP32 PIR sensor to a Grafana dashboard on AWS.**

![ESP32](https://img.shields.io/badge/ESP32-GPIO%2027-E7352C?style=for-the-badge&logo=espressif&logoColor=white)
![MQTT](https://img.shields.io/badge/MQTT-Mosquitto-660066?style=for-the-badge&logo=eclipsemosquitto&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-Metrics-E6522C?style=for-the-badge&logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-Dashboards-F46800?style=for-the-badge&logo=grafana&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-IaC-7B42BC?style=for-the-badge&logo=terraform&logoColor=white)
![Jenkins](https://img.shields.io/badge/Jenkins-CI%2FCD-D24939?style=for-the-badge&logo=jenkins&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-eu--north--1-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)

</div>

---

## 📑 Table of Contents

1. [Overview](#-overview)
2. [Architecture](#-architecture)
3. [Security Notes](#-security-notes)
4. [Requirements](#-requirements)
5. [Local Test (WSL2 + Docker)](#-local-test-wsl2--docker)
6. [Terraform and AWS Setup](#-terraform-and-aws-setup)
7. [AWS Infrastructure Verification](#-aws-infrastructure-verification)
8. [One-Time Server Setup](#-one-time-server-setup)
9. [Jenkins Setup and First Deploy](#-jenkins-setup-and-first-deploy)
10. [End-to-End Test](#-end-to-end-test)
11. [Troubleshooting](#-troubleshooting)

---

## 🔭 Overview

The ESP32 reads a PIR sensor on **GPIO 27** and publishes motion and status messages to **Mosquitto**. A **Python exporter** subscribes to MQTT and exposes Prometheus metrics. **Grafana** displays motion, device status, message age, and hourly event counts.

| Layer | What it does |
|---|---|
| 📟 **Device** | ESP32 + PIR sensor, publishes MQTT over Wi-Fi |
| 🐳 **Monitoring stack** | Mosquitto, Python exporter, Prometheus, Grafana (Docker Compose on EC2) |
| ☁️ **AWS** | EC2/EIP, ECR, ALB, CloudFront, Security Groups, S3 Terraform state |
| 🏗️ **IaC** | Terraform provisions the AWS infrastructure |
| 🔁 **CI/CD** | Jenkins lints, tests, builds, pushes to ECR, and deploys over SSH |

---

## 🏛️ Architecture

<p align="center">
  <img src="docs/architecture.png" alt="AWS architecture diagram for the ESP32 PIR Stadium Gate Motion Monitoring System" width="100%">
</p>

<p align="center"><sub>Editable vector source: <a href="docs/architecture.svg"><code>docs/architecture.svg</code></a></sub></p>

### Data flow

| # | Step | Detail |
|:-:|---|---|
| 1 | PIR detects motion | Sensor output on GPIO 27 |
| 2 | ESP32 publishes | MQTT topic `sensors/esp32-01/motion` over Wi-Fi |
| 3 | Mosquitto receives | Authenticated MQTT session |
| 4 | Exporter updates metrics | Subscribes to MQTT, exposes `:8000/metrics` |
| 5 | Prometheus scrapes and stores | Every 15 s |
| 6 | Grafana visualizes | PromQL queries, dashboards on `:3000` |
| 7 | User views securely | Browser → CloudFront (HTTPS) → ALB → Grafana |

### Key metrics

| Metric | Meaning |
|---|---|
| `pir_motion_state` | Current motion state |
| `pir_motion_events_total` | Total motion events |
| `pir_last_seen_timestamp_seconds` | Timestamp of the last message (message age) |
| `pir_device_online` | Device online status |

### Ports and access

| Port | Protocol | Purpose | Allowed from |
|:-:|---|---|---|
| 1883 | MQTT | ESP32 → Mosquitto | `device_cidr` |
| 22 | SSH | Admin and Jenkins deploy | `admin_cidr` (+ optional `jenkins_cidr`) |
| 3000 | HTTP | Grafana | ALB security group |
| 80 | HTTP | ALB listener (CloudFront origin) | CloudFront origin-facing prefix list |
| 443 | HTTPS | Browser → CloudFront | Public |
| 8000 | HTTP | Exporter `/metrics` | Prometheus (Compose network) |

---

## 🔐 Security Notes

> [!CAUTION]
> Never commit `.env`, `secrets.h`, Mosquitto `passwd`, Terraform state, or `.tfvars`. Copy the supplied examples and provide real values locally.

> [!WARNING]
> A Wi-Fi password was previously present in the firmware file. **Rotate it**, even though the current sketch now reads the ignored `secrets.h`.

> [!IMPORTANT]
> The public Grafana URL uses CloudFront's AWS-provided hostname and HTTPS from the browser to CloudFront. CloudFront-to-ALB origin traffic is **HTTP**, and the ALB accepts requests only from CloudFront's origin-facing network. Use a custom domain and ACM certificate for end-to-end TLS before handling sensitive data.

> [!NOTE]
> CloudFront and an internet-facing ALB have ongoing AWS costs. Review the estimate in AWS Pricing Calculator before applying.

> [!TIP]
> Restrict AWS access using least-privilege IAM permissions. Never expose SSH, Jenkins, or Grafana administrative access to the entire internet.

---

## 🧰 Requirements

| Area | Needs |
|---|---|
| **Local** | WSL2 with Docker Desktop, WSL integration enabled, Docker Compose v2 |
| **Firmware** | Arduino IDE or CLI with ESP32 board support and PubSubClient |
| **Infrastructure** | Terraform 1.10+, AWS CLI credentials with permission to provision the resources, an SSH key pair |
| **CI/CD** | Jenkins with Docker, AWS CLI, SSH Agent, AWS Credentials Binding, and Workspace Cleanup plugins |

---

## 🧪 Local Test (WSL2 + Docker)

From WSL, enable Docker Desktop integration for the distro. Mosquitto needs a password file whose password matches the exporter and ESP32 configuration.

**1. Create the environment file**

```bash
cd deploy
cp .env.example .env
```

Edit `.env` and set unique `MQTT_PASS` and `GRAFANA_PASS` values.

**2. Generate the broker password file** (enter the same MQTT password when prompted)

```bash
docker run --rm -it --user 0 -v "$PWD:/mosquitto/config" eclipse-mosquitto:2 \
  mosquitto_passwd -c /mosquitto/config/passwd esp32

sudo chown 1883:1883 passwd
sudo chmod 600 passwd
```

**3. Start the local stack** (Compose automatically merges `docker-compose.override.yml`)

```bash
docker compose --env-file .env up --build -d
```

| Service | URL |
|---|---|
| Grafana | `http://localhost:3000` (user `admin`, password from `GRAFANA_PASS`) |
| Prometheus | `http://localhost:9090` |
| Exporter metrics | `http://localhost:8000/metrics` |

**4. Run Python lint and unit tests in Docker** (no host Python venv needed)

```bash
cd ../exporter

docker run --rm -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$PWD:/work" -w /work python:3.12-slim sh -c \
  'pip install --disable-pip-version-check -r requirements.txt flake8 pytest &&
   flake8 app.py test_app.py --max-line-length=100 &&
   pytest -q -p no:cacheprovider'
```

**5. Configure the ESP32 on the LAN**

Copy `firmware/pir_mqtt/secrets.example.h` to the ignored `secrets.h`, then set:

- Wi-Fi name and password
- MQTT host reachable from the device
- MQTT password
- Unique device ID

> [!NOTE]
> With WSL2, LAN devices can often reach Docker Desktop's published ports. With Docker Engine installed only inside WSL, configure Windows port forwarding/firewall rules or run the broker on a LAN-reachable host. Restrict MQTT access to the trusted home network.

---

## ☁️ Terraform and AWS Setup

Use the AWS CLI profile/role that should own the resources and confirm the account before provisioning:

```bash
aws sts get-caller-identity
cd terraform
```

### 1. Create the remote state bucket

Create a globally unique, private S3 bucket for state (replace the bucket name):

```bash
aws s3api create-bucket \
  --bucket YOUR-UNIQUE-STATE-BUCKET \
  --region eu-north-1 \
  --create-bucket-configuration LocationConstraint=eu-north-1

aws s3api put-public-access-block \
  --bucket YOUR-UNIQUE-STATE-BUCKET \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

aws s3api put-bucket-versioning \
  --bucket YOUR-UNIQUE-STATE-BUCKET \
  --versioning-configuration Status=Enabled

aws s3api put-bucket-encryption \
  --bucket YOUR-UNIQUE-STATE-BUCKET \
  --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
```

### 2. Configure local-only inputs and the backend

```bash
test -f terraform.tfvars || cp terraform.tfvars.example terraform.tfvars
test -f backend.hcl || cp backend.hcl.example backend.hcl
```

- Edit `terraform.tfvars` with real public IPs in `/32` form and the SSH key path.
- Edit `backend.hcl` with the bucket name.

This configuration reuses the default VPC and subnets, consistent with the existing EC2 instance.

### 3. Initialize

If an existing local Terraform state should be preserved, migrate it:

```bash
terraform init -migrate-state -backend-config=backend.hcl
```

On a fresh setup:

```bash
terraform init -reconfigure -backend-config=backend.hcl
```

> [!WARNING]
> This workspace already has local state and variables for existing EC2/EIP/ECR resources. Preserve them; do not delete or overwrite them.

### 4. Plan and apply

Review `terraform plan` carefully. **Do not apply if it proposes replacing the EC2 instance or Elastic IP unexpectedly.**

```bash
terraform fmt -recursive
terraform validate
terraform plan
terraform apply
terraform output
```

The apply provisions or reuses EC2/EIP, ECR, SSM/ECR-pull IAM permissions, an ALB, and CloudFront. CloudFront may take several minutes to deploy.

Get the AWS-provided Grafana HTTPS URL:

```bash
terraform output -raw grafana_url
```

The ALB does not accept direct public requests; its security group permits the CloudFront origin-facing prefix list. MQTT is limited to `device_cidr`, and SSH is limited to `admin_cidr` plus optional `jenkins_cidr`.

---

## 🔍 AWS Infrastructure Verification

These are **read-only** inspection commands. They do not create, modify, or delete AWS resources.

| | |
|---|---|
| **Expected account** | `341147942717` |
| **Region** | `eu-north-1` |

<details>
<summary><b>1. Verify AWS identity and region</b></summary>

```bash
aws sts get-caller-identity
aws configure get region
```

Confirm the returned account owns this project before running further commands.

</details>

<details>
<summary><b>2. Check EC2 instance</b></summary>

```bash
aws ec2 describe-instances \
  --region eu-north-1 \
  --instance-ids i-011677c84f232e653 \
  --query 'Reservations[].Instances[].{
    InstanceId:InstanceId,
    State:State.Name,
    Type:InstanceType,
    PublicIP:PublicIpAddress,
    PrivateIP:PrivateIpAddress,
    SecurityGroups:SecurityGroups[].GroupId,
    IAMProfile:IamInstanceProfile.Arn
  }' \
  --output table
```

| Field | Expected |
|---|---|
| Instance ID | `i-011677c84f232e653` |
| Public IP | `51.20.113.65` |
| Private IP | `172.31.4.88` |
| State | `running` |

</details>

<details>
<summary><b>3. Check Elastic IP</b></summary>

```bash
aws ec2 describe-addresses \
  --region eu-north-1 \
  --allocation-ids eipalloc-02d000d75db3bc645 \
  --output table
```

Confirm the Elastic IP is associated with the expected EC2 instance.

</details>

<details>
<summary><b>4. Check S3 Terraform backend</b></summary>

The S3 bucket stores Terraform state. It does **not** store motion events or Prometheus metrics.

```bash
aws s3api head-bucket \
  --bucket pir-motion-tfstate-341147942717

aws s3api get-bucket-versioning \
  --bucket pir-motion-tfstate-341147942717

aws s3api get-bucket-encryption \
  --bucket pir-motion-tfstate-341147942717

aws s3api get-public-access-block \
  --bucket pir-motion-tfstate-341147942717
```

Check whether the Terraform state object exists (metadata only, not contents):

```bash
aws s3api head-object \
  --bucket pir-motion-tfstate-341147942717 \
  --key pir-motion/terraform.tfstate
```

</details>

<details>
<summary><b>5. Check Amazon ECR</b></summary>

```bash
aws ecr describe-repositories \
  --region eu-north-1 \
  --repository-names pir-exporter \
  --output table
```

List published image tags and push timestamps:

```bash
aws ecr describe-images \
  --region eu-north-1 \
  --repository-name pir-exporter \
  --query 'imageDetails[].{
    Tags:imageTags,
    Pushed:imagePushedAt,
    Size:imageSizeInBytes
  }' \
  --output table
```

</details>

<details>
<summary><b>6. Check Application Load Balancer</b></summary>

```bash
aws elbv2 describe-load-balancers \
  --region eu-north-1 \
  --names pir-grafana \
  --query 'LoadBalancers[].{
    Name:LoadBalancerName,
    State:State.Code,
    DNS:DNSName,
    Scheme:Scheme,
    Type:Type
  }' \
  --output table
```

Check Grafana target health (expected state: `healthy`):

```bash
aws elbv2 describe-target-health \
  --region eu-north-1 \
  --target-group-arn arn:aws:elasticloadbalancing:eu-north-1:341147942717:targetgroup/pir-grafana/2b8c6dad563406c8 \
  --output table
```

</details>

<details>
<summary><b>7. Check CloudFront distribution</b></summary>

```bash
aws cloudfront get-distribution \
  --id E2BQHFITAXMAT4 \
  --query 'Distribution.{
    Status:Status,
    Enabled:DistributionConfig.Enabled,
    Domain:DomainName,
    Origins:DistributionConfig.Origins.Items[].DomainName
  }' \
  --output json
```

| Field | Expected |
|---|---|
| Status | `Deployed` |
| Enabled | `true` |
| Domain | `d17cuqvums3o38.cloudfront.net` |

</details>

<details>
<summary><b>8. Check Security Groups</b></summary>

```bash
aws ec2 describe-security-groups \
  --region eu-north-1 \
  --group-ids sg-0b8fde971e1357cef sg-0e4f2ad3acc7a9b3b \
  --query 'SecurityGroups[].{
    Name:GroupName,
    ID:GroupId,
    Inbound:IpPermissions,
    Outbound:IpPermissionsEgress
  }' \
  --output json
```

Verify that:

- [ ] SSH is restricted to trusted administrative IP addresses
- [ ] MQTT is restricted to the configured device CIDR
- [ ] Grafana port 3000 accepts traffic from the ALB security group
- [ ] ALB inbound traffic is restricted to CloudFront's origin-facing prefix list
- [ ] ALB outbound traffic permits TCP 3000 to the EC2 security group

</details>

<details>
<summary><b>9. Check Terraform state</b></summary>

From the local WSL terminal:

```bash
cd ~/esp32-motion/terraform || exit 1

terraform workspace show
terraform state list
terraform output
```

`terraform state list` shows which resources Terraform currently manages. Compare them with the deployed AWS resources.

> [!WARNING]
> Terraform state is sensitive infrastructure data. Do not paste its full contents or commit it to Git.

</details>

---

## 🖥️ One-Time Server Setup

Wait for EC2 user-data to finish, then connect using the EIP from `terraform output -raw server_ip`.

**1. Create the server's private environment file**

```bash
ssh ubuntu@"$(terraform output -raw server_ip)"

sudo install -o ubuntu -g ubuntu -m 600 /dev/null /opt/pir/.env
nano /opt/pir/.env
```

Add these entries (substitute real values; do not commit):

```dotenv
MQTT_PASS=the-same-long-random-password-used-in-mosquitto-passwd
GRAFANA_PASS=a-different-long-random-password
GRAFANA_ROOT_URL=https://YOUR-DISTRIBUTION.cloudfront.net/
GRAFANA_COOKIE_SECURE=true
```

**2. Generate the Mosquitto password file** (enter the same MQTT password)

```bash
sudo docker run --rm -it --user 0 -v /opt/pir:/mosquitto/config eclipse-mosquitto:2 \
  mosquitto_passwd -c /mosquitto/config/passwd esp32

sudo chown 1883:1883 /opt/pir/passwd
sudo chmod 600 /opt/pir/passwd
```

**3. Authorize Jenkins**

Add the Jenkins controller/agent public key to the Ubuntu user's `authorized_keys`, or use the matching key pair created for Terraform. Ensure the Jenkins public IP is in `jenkins_cidr`.

> [!NOTE]
> The instance role provides ECR pull access; no AWS keys belong on the EC2 host.

---

## 🔁 Jenkins Setup and First Deploy

1. Install and configure Docker and AWS CLI on the Jenkins agent, along with the required Jenkins plugins.
2. Ensure the agent can access Docker, then add credentials:
   - AWS credentials with ID `aws-ecr`
   - SSH private-key credentials with ID `server-ssh`
3. Configure a **multibranch pipeline** for this repository so `when { branch 'main' }` works.
4. The deploy stage explicitly uses only `docker-compose.yml` (never the local override) and does not overwrite server `.env` or `passwd`.
5. On a main-branch build, set:
   - `AWS_ACCOUNT_ID` to the account portion of `terraform output -raw ecr_registry`
   - `SERVER_IP` to `terraform output -raw server_ip`
6. Run the build.

```mermaid
flowchart LR
    A[GitHub] --> B[Lint + Test]
    B --> C[Docker Build]
    C --> D[Push to ECR]
    D --> E[SSH Deploy to EC2]
    E --> F[docker compose pull / up -d]
```

---

## ✅ End-to-End Test

1. Confirm Grafana loads at the `grafana_url` output and sign in with the configured admin password.
2. Configure `secrets.h` on the ESP32 with the EC2 EIP as `MQTT_HOST`, the matching broker credentials, and the correct device ID. Upload and open Serial Monitor at **115200 baud**.
3. Trigger the PIR and verify `pir_motion_state`, `pir_motion_events_total`, `pir_last_seen_timestamp_seconds`, and `pir_device_online` in Grafana or Prometheus.
4. Disconnect the device to verify offline status, then leave it silent for over two minutes to check the Prometheus alert rules.

> [!NOTE]
> Prometheus evaluates the rules; notification delivery requires separately configuring an Alertmanager receiver.

---

## 🛠️ Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Mosquitto exits or denies connections | Missing `passwd`, or MQTT password differs | Generate `passwd` with `mosquitto_passwd`; align `.env` and firmware secrets |
| Exporter cannot connect to broker | Wrong broker hostname/credentials, or broker startup/network issue | Check `docker compose logs mosquitto exporter`; confirm `MQTT_HOST`, `MQTT_PASS`, and broker user |
| No exporter metrics | Exporter container stopped, or local compose override omitted | Use the default local Compose file discovery and inspect exporter logs |
| Grafana shows no metrics | Prometheus cannot scrape exporter | Check `http://localhost:9090/targets` locally and inspect Prometheus logs |
| Jenkins lint stage fails | Python dependencies or source style issue | Run the documented lint and pytest commands |
| Jenkins cannot push to ECR | Wrong AWS credential/account/region or missing ECR permissions | Verify the credential and account ID match Terraform output |
| Jenkins SSH/deploy fails | Missing server IP/key, or Jenkins source IP not allowed | Set `SERVER_IP`, configure `server-ssh`, add `jenkins_cidr`, verify `/opt/pir/.env` exists |
| Grafana URL returns 502/503 | CloudFront/ALB still deploying, or target unhealthy | Wait for distribution deployment; check target health and `docker compose ps` on EC2 |
| Device cannot reach MQTT over WSL2 | WSL/Docker port not LAN-forwarded, or AWS ingress CIDR wrong | Configure Windows forwarding/firewall and set `device_cidr` to the home public IP |
| Device remains online after disconnect | MQTT Last Will not received, or exporter unavailable | Check Mosquitto logs, LWT topic, MQTT connection, and exporter status metric |
| AWS infrastructure differs from Terraform state | Manual AWS changes or stale Terraform state | Inspect `terraform plan` and AWS resource details first. Do not apply until unexpected replacements or deletions are understood. |

---

<div align="center">

**ESP32 · MQTT · Prometheus · Grafana · Terraform · Jenkins · AWS**

</div>