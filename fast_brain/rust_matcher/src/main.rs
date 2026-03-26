use aho_corasick::AhoCorasick;
use futures_util::StreamExt;
use serde::Deserialize;
use std::collections::HashMap;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::time::Instant;
use tokio_tungstenite::{connect_async, tungstenite::protocol::Message};
use memmap2::Mmap;
use std::sync::atomic::{AtomicU64, Ordering};

#[derive(Deserialize, Debug)]
struct RuleInput {
    action: String,
    confidence: f64,
    impact_expected: f64,
}

#[derive(Deserialize, Debug)]
struct RulesFile {
    asset: String,
    keywords: HashMap<String, RuleInput>,
}



#[derive(Clone, Copy)]
struct CompiledRule {
    is_buy: bool,
    confidence: f64,
    impact_expected: f64,
}

struct FastMatcher {
    automaton: AhoCorasick,
    rules: Vec<CompiledRule>,
    asset: String,
    capital_override: f64,
    max_exposure: f64,
    mmap: Option<Mmap>, // IPC Reader
    zmq_socket: zmq::Socket,
}

impl FastMatcher {
    pub fn new(rules_path: &str, shm_path: &str) -> Self {
        let data = fs::read_to_string(rules_path).expect("No se encontró rules.json");
        let parsed: RulesFile = serde_json::from_str(&data).expect("Error parseando rules.json");

        let mut patterns = Vec::new();
        let mut compiled_rules = Vec::new();

        for (kw, rule) in parsed.keywords {
            patterns.push(kw.to_lowercase());
            compiled_rules.push(CompiledRule {
                is_buy: rule.action == "BUY",
                confidence: rule.confidence,
                impact_expected: rule.impact_expected,
            });
        }

        let ac = AhoCorasick::builder()
            .ascii_case_insensitive(true)
            .build(&patterns)
            .expect("Error construyendo Aho-Corasick");

        // Intentar conectar a la Memoria Compartida escrita por Python
        let mmap = if let Ok(file) = OpenOptions::new().read(true).open(shm_path) {
            println!("✅ Conectado al IPC de Riesgo en {}", shm_path);
            Some(unsafe { Mmap::map(&file).unwrap() })
        } else {
            println!("⚠️ No se detectó Memoria Compartida IPC en {}. Usando Kelly Estático.", shm_path);
            None
        };

        let ctx = zmq::Context::new();
        let zmq_socket = ctx.socket(zmq::PUSH).expect("Fallo creando socket PUSH ZMQ");
        zmq_socket.connect("tcp://127.0.0.1:5555").expect("Fallo conectando PUSH socket ZMQ a puerto 5555");

        Self {
            automaton: ac,
            rules: compiled_rules,
            asset: parsed.asset,
            capital_override: 100_000.0, // Default
            max_exposure: 0.05,
            mmap,
            zmq_socket,
        }
    }

    #[inline(always)]
    fn get_dynamic_risk_params(&self) -> (f64, f64) {
        // Validación IPC Lock-Free mediante patrón Seqlock (Evita Torn Reads)
        if let Some(ref m) = self.mmap {
            if m.len() >= 32 {
                let ptr = m.as_ptr() as *const AtomicU64;
                let slice = unsafe { std::slice::from_raw_parts(ptr, 4) };
                
                // 1. Leer secuencia inicio (Acquire para prevenir reordenamiento de CPU)
                let seq1 = slice[0].load(Ordering::Acquire);
                
                // Si es impar, Python está en medio de una escritura. Usar default instantáneo.
                if seq1 % 2 != 0 || seq1 == 0 {
                    return (self.capital_override, 1.0);
                }
                
                // 2. Leer payload
                let capital_bits = slice[1].load(Ordering::Relaxed);
                let risk_bits = slice[2].load(Ordering::Relaxed);
                
                // 3. Leer secuencia fin
                let seq2 = slice[3].load(Ordering::Acquire);
                
                // Si las secuencias coinciden, no hubo colisión de concurrencia.
                if seq1 == seq2 {
                    let capital = f64::from_bits(capital_bits);
                    let risk_mult = f64::from_bits(risk_bits);
                    if capital > 0.0 {
                        return (capital, risk_mult);
                    }
                }
            }
        }
        (self.capital_override, 1.0)
    }

    #[inline(always)]
    pub fn calculate_position_size(&self, confidence: f64, impact_expected: f64) -> f64 {
        let (current_capital, vix_multiplier) = self.get_dynamic_risk_params();
        
        let base_risk = 1.0;
        let r = impact_expected.abs() / base_risk;
        if r <= 0.0 {
            return 0.0;
        }
        
        let kelly_fraction = confidence - ((1.0 - confidence) / r);
        if kelly_fraction <= 0.0 {
            return 0.0;
        }
        
        let fraction_to_bet = (kelly_fraction * vix_multiplier).min(self.max_exposure);
        current_capital * fraction_to_bet
    }

    #[inline(always)]
    pub fn process_message(&self, msg_text: &str) {
        // --- AUDITORÍA DE RIESGO: PREVENCIÓN DOS (Denial of Service) ---
        // Si el WS inyecta strings masivos o infinitos, destruye la CPU (Aho-Corasick) 
        // o explota la memoria. Lo matamos en <1ns si supera 2048 bytes.
        if msg_text.len() > 2048 {
            return; 
        }

        let t0 = Instant::now();

        // Acelerador de JSON: Buscador rápido lineal de bytes para extraer "headline" sin parsearlo
        let headline_idx = match msg_text.find("\"headline\":\"") {
            Some(idx) => idx + 12,
            None => return,
        };
        let after_headline = &msg_text[headline_idx..];
        let headline_end_idx = match after_headline.find('"') {
            Some(idx) => idx,
            None => return,
        };
        let headline = &after_headline[..headline_end_idx];

        if let Some(mat) = self.automaton.find(headline) {
            let rule = unsafe { self.rules.get_unchecked(mat.pattern().as_usize()) };
            let size = self.calculate_position_size(rule.confidence, rule.impact_expected);

            if size > 0.0 {
                // Conversión de tamaño en USD a lotes estándar de Forex (1 lote = 100,000 uds)
                let lots = size / 100_000.0;
                let action = if rule.is_buy { 0 } else { 1 };
                let max_slippage = 3;
                
                // 1. Usamos un buffer pre-alocado en el Stack (Caché L1) para no pedir RAM al OS (Zero-Allocation)
                let mut tcp_buffer_sim = [0u8; 64];
                let mut cursor = std::io::Cursor::new(&mut tcp_buffer_sim[..]);
                
                // 2. Escribimos directamente en bytes
                let _ = write!(
                    &mut cursor,
                    "{}|{}|{:.2}|{}",
                    self.asset, action, lots, max_slippage
                );
                
                let filled_length = cursor.position() as usize;
                
                // 3. Enviamos con DONTWAIT para garantizar latencia O(1) sin bloqueos
                let _ = self.zmq_socket.send(&tcp_buffer_sim[..filled_length], zmq::DONTWAIT);
                
                let t_end = t0.elapsed();
                let nanos = t_end.as_nanos();
                
                let payload_str = std::str::from_utf8(&tcp_buffer_sim[..filled_length]).unwrap_or("");
                println!("[RUST] MATCH! Latencia Core (Regex -> Memoria -> ZMQ): {} ns ({} µs) | Msg Red: {}", 
                         nanos, nanos as f64 / 1000.0, payload_str);
            }
        }
    }
}

#[tokio::main]
async fn main() {
    println!("============== RUST FAST IPC MATCH ENGINE ==============");
    
    let rules_path = std::env::current_dir().unwrap().parent().unwrap().join("rules.json");
    
    #[cfg(target_os = "windows")]
    let mmap_path = "C:\\temp\\hft_risk_shm.bin";
    
    #[cfg(not(target_os = "windows"))]
    let mmap_path = "/tmp/hft_risk_shm.bin";
    
    let matcher = FastMatcher::new(rules_path.to_str().unwrap_or("../../rules.json"), mmap_path);

    let ws_url = "ws://127.0.0.1:8765";
    println!("📡 Conectando a {}", ws_url);

    let (ws_stream, _) = match connect_async(ws_url).await {
        Ok(s) => s,
        Err(e) => {
            eprintln!("🔴 Protocol TCP Connect Error: {}", e);
            return;
        }
    };

    println!("⚡ Socket asíncrono conectado exitosamente. Escuchando latencia...");
    let (_, mut read) = ws_stream.split();

    while let Some(msg) = read.next().await {
        if let Ok(Message::Text(text)) = msg {
            matcher.process_message(&text);
        }
    }
}
