variable "aws_region" {
  description = "Región de AWS, buscar la más cercana al Exchange (Ej: us-east-1 para US Exchanges/Polygon, us-east-2, etc)."
  type        = string
  default     = "us-east-1"
}

variable "ami_id" {
  description = "ID de la AMI optimizada (Amazon Linux 2023 o Ubuntu 22.04 LTS)."
  type        = string
  default     = "ami-0c7217cdde317cfec" # Cambiar según región
}
