terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# ==========================================
# 1. VPC PRIVADA ESTRICTA PARA HIGH FREQUENCY TRADING
# ==========================================
resource "aws_vpc" "hft_vpc" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name = "HFT-Latency-VPC"
  }
}

resource "aws_subnet" "hft_subnet" {
  vpc_id                  = aws_vpc.hft_vpc.id
  cidr_block              = "10.0.1.0/24"
  map_public_ip_on_launch = true # Quitar para máxima seguridad real via AWS Direct Connect
  availability_zone       = "${var.aws_region}a"

  tags = {
    Name = "HFT-Subnet-LowLatency"
  }
}

# ==========================================
# 2. PLACEMENT GROUP (PROXIMIDAD FÍSICA)
# ==========================================
# Agrupa las instancias de EC2 físicamente en el mismo rack de AWS 
# para garantizar el mínimo RTT (Round Trip Time).
resource "aws_placement_group" "hft_cluster" {
  name     = "HFT-ZeroJitter-Cluster"
  strategy = "cluster"
}

# ==========================================
# 3. INTERFACES DE RED ELÁSTICAS (ENI) 
# ==========================================
# Evita el overhead de Virtualización usando bypass SR-IOV (Elastic Network Adapter)
resource "aws_network_interface" "hft_eni" {
  subnet_id       = aws_subnet.hft_subnet.id
  private_ips     = ["10.0.1.50"]
  security_groups = [aws_security_group.hft_sg.id]
}

# ==========================================
# 4. INSTANCIAS DE COMPUTACIÓN BARE-METAL
# ==========================================
# c6i.metal o instancias computacionales para poder ajustar el Kernel huésped al máximo (Zero Virtualization Overhead)
resource "aws_instance" "hft_engine" {
  ami           = var.ami_id # Amazon Linux 2023 o Ubuntu 22.04 LTS optimizado
  instance_type = "c6i.metal"
  
  placement_group = aws_placement_group.hft_cluster.id
  
  network_interface {
    network_interface_id = aws_network_interface.hft_eni.id
    device_index         = 0
  }

  user_data = <<-EOF
              #!/bin/bash
              # Aquí ejecutarías el init script de tuning, ej: /tuning.sh
              echo "HFT Engine Bare-Metal Initialized" > /var/log/hft_init.log
              EOF

  tags = {
    Name = "HFT-Rust-Core"
  }
}

# ==========================================
# 5. GRUPOS DE SEGURIDAD (SOLO LO JUSTO Y NECESARIO)
# ==========================================
resource "aws_security_group" "hft_sg" {
  name        = "hft_strict_sg"
  description = "Alow inbound WS and external trade routing"
  vpc_id      = aws_vpc.hft_vpc.id

  # Ingreso a InfluxDB / Dashboards (Internal / VPN solo idealmente)
  ingress {
    from_port   = 8086
    to_port     = 8086
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # SSH
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
