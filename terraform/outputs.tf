output "server_ip" {
  description = "EC2 Elastic IP, used by Jenkins deployment and ESP32 MQTT."
  value       = aws_eip.pir.public_ip
}

output "ecr_registry" {
  description = "ECR registry hostname used by Jenkins."
  value       = split("/", aws_ecr_repository.exporter.repository_url)[0]
}

output "ecr_repo_url" {
  description = "Exporter image repository URL."
  value       = aws_ecr_repository.exporter.repository_url
}

output "grafana_url" {
  description = "AWS-provided HTTPS URL for Grafana."
  value       = "https://${aws_cloudfront_distribution.grafana.domain_name}"
}