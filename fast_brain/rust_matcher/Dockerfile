# ==========================================
# STAGE 1: COMPILACIÓN (BUILDER)
# ==========================================
# Usamos una imagen de Rust oficial pesada pero potente
FROM rust:1.72 AS builder

# Establecemos el target musl para dependencias C totalmente estáticas.
# Esto asegura que el binario corra en cualquier lugar sin depender de glibc local.
RUN rustup target add x86_64-unknown-linux-musl

WORKDIR /usr/src/fast_brain
# Capa de optimización: Solo copiamos Cargo.toml para cachear dependencias primero
COPY Cargo.toml Cargo.lock ./
# Truco: Compilar código vacío temporal para pre-bajar todo el índice de Crates (tokio, serde)
RUN mkdir src && echo "fn main() {}" > src/main.rs \
    && cargo build --release --target x86_64-unknown-linux-musl \
    && rm -f target/x86_64-unknown-linux-musl/release/deps/rust_matcher* \
    && rm -rf src

# Ahora copiamos nuestro código real de HFT
COPY src ./src
# Compila con las máximas optimizaciones LTO y Release puro
RUN cargo build --release --target x86_64-unknown-linux-musl

# ==========================================
# STAGE 2: PRODUCCIÓN (DISTROLESS)
# ==========================================
# Google Distroless no tiene shell, wget, ni nada. Superficie de ataque 0.
# Extremadamente rápido al bootear y mínimo overhead de capas.
FROM gcr.io/distroless/static-debian11

# Importamos el binario compilado de la fase 1
COPY --from=builder /usr/src/fast_brain/target/x86_64-unknown-linux-musl/release/rust_matcher /usr/local/bin/

# Necesitamos el archivo de reglas en el contenedor
COPY rules.json /rules.json 

# Variable de entorno para indicarle al binario la ruta
ENV RULES_PATH="/rules.json"

# Ejecutamos el motor como entrypoint principal.
CMD ["/usr/local/bin/rust_matcher"]
