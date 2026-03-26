output "hft_instance_ip" {
  description = "Dirección IP Privada de la interfaz ENI Optimizado de Alta Frecuencia"
  value       = aws_instance.hft_engine.private_ip
}
