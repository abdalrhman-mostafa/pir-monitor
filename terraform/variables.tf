variable "region" {
  description = "AWS deployment region."
  type        = string
  default     = "eu-north-1"
}

variable "public_key_path" {
  description = "Path to the SSH public key for administrator/Jenkins access."
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

variable "admin_cidr" {
  description = "Administrator's public IPv4 CIDR permitted to SSH, for example 203.0.113.10/32."
  type        = string
}

variable "jenkins_cidr" {
  description = "Optional Jenkins public IPv4 CIDR permitted to SSH."
  type        = string
  default     = ""
}

variable "device_cidr" {
  description = "ESP32/home public IPv4 CIDR permitted to connect to MQTT, usually a /32."
  type        = string
}

