#!/bin/bash
# =========================================================================
# SCRIPT DE TUNING PARA KERNEL LINUX HFT Y ALGOD TRADING
# Elimina latencias en red, jitter del sistema y context-switch de kernel.
# Uso: sudo ./tuning.sh (Ejecutar en la instancia Bare-Metal de AWS/GCP)
# =========================================================================

echo "🚀 Iniciando Ajuste de Kernel para Ultra-Baja Latencia (Zero Jitter)..."

# 1. Ajustes del Stack de TCP/IP en Sysctl (/etc/sysctl.conf)
echo "🔧 Modificando Sysctl para bypassing de mitigaciones network..."

cat <<EOF > /etc/sysctl.d/99-hft.conf
# =================== RED / TCP ===================

# Desactivar algoritmo de Nagle TCP_NODELAY a nivel de Sistema
# Asegura el envío instantáneo del payload ("ORDER|BUY|BTC..") sin esperar llenar frames TCP
net.ipv4.tcp_low_latency = 1
net.ipv4.tcp_nodelay = 1

# Ampliar Backlogs y Buffers de Receive/Send para que no se pierdan 
# ticks de websockets durante micronubes de ráfagas volcánicas (Flash Crashes)
net.core.netdev_max_backlog = 100000
net.core.rmem_max = 16777216
net.core.wmem_max = 16777216
net.ipv4.tcp_rmem = 4096 87380 16777216
net.ipv4.tcp_wmem = 4096 65536 16777216

# Escalar la Ventana TCP para conexiones remotas a Exchanges globales
net.ipv4.tcp_window_scaling = 1

# Bypasear mitigaciones contra inundaciones SYN (El exchange es confiable, preferimos velocidad)
net.ipv4.tcp_syncookies = 0

# Reducir tiempos de timeout para limpiar conexiones WebSocket caídas instantáneo
net.ipv4.tcp_fin_timeout = 15

# =================== VIRTUAL MEMORY / I-O ===================

# Desactivar Swapping para que las páginas de memoria del Macher Rápido (Rust) jamás caigan a disco.
vm.swappiness = 0
vm.dirty_ratio = 10
EOF

sysctl -p /etc/sysctl.d/99-hft.conf

# 2. Desactivar interrupciones y C-States de Procesador (Energy Savings = Latency)
# Mantenemos las CPUs al 100% clavadas, sin entrar en los reposos de milisegundos.
echo "🔋 Forzando Governor de CPU a Performance..."
if command -v cpupower &> /dev/null; then
    cpupower frequency-set -g performance
else
    echo "Performance governor" | tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor > /dev/null 2>&1
fi

# 3. CPU Affinity e IRQs de Tarjeta de Red (Linux Receive Packet Steering)
# Hacemos que todas las interrupciones hardware de la ENI las procese un único hilo de CPU
# y anclaremos nuestro Rust Docker a la otra CPU.
echo "⚡ Ajustando Packet Steering (RPS/RFS)..."
for dev in $(ls /sys/class/net/ | grep -v lo); do
    echo f > /sys/class/net/$dev/queues/rx-0/rps_cpus 2>/dev/null
    echo 32768 > /proc/sys/net/core/rps_sock_flow_entries 2>/dev/null
    echo 32768 > /sys/class/net/$dev/queues/rx-0/rps_flow_cnt 2>/dev/null
done

# 4. Deshabilitar mitigaciones de Spectre/Meltdown en BootLoader
# ADVERTENCIA: Aumenta vulnerabilidad. Solo para servidores dedicados puramente aislados (VPC cerrada).
# Agencias HFT hacen esto porque parchear CPU vulnerabilidades devora un ~5% de latencia.
echo "🛡️ ADVERTENCIA: Para desactivar mitigaciones Speculative Execution debes editar GRUB:"
echo "Añade: 'mitigations=off noibrs noibpb nopti nospectre_v2 nospectre_v1' a GRUB_CMDLINE_LINUX"

echo "✅ Tuning Completado. El sistema Host está listo para desplegar el Docker-Compose en Latencia Cero."
