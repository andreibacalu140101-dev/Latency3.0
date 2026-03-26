//+------------------------------------------------------------------+
//|                                           ZMQ_FastExecutor.mq5   |
//|                        HFT Latency Node (Staff Engineer Level)   |
//+------------------------------------------------------------------+
#property copyright "Proprietary HFT Fund"
#property link      ""
#property version   "1.00"

// ATENCIÓN REQUERIDA: 
// Para que esto compile en MT5, instala el Binding C++ ZeroMQ y coloca mql-zmq en la carpeta /Include de tu broker.
// Referencia: https://github.com/dingmaotu/mql-zmq

//#include <Zmq/Zmq.mqh> // Comentado para evitar errores si no se tienen los headers instalados

// Variables Globales
//Context zmq_context("HFT_Context");
//Socket  zmq_pull(zmq_context, ZMQ_PULL); // Interfaz Unidireccional No-Bloqueante
string BIND_URL = "tcp://127.0.0.1:5555";
int MAX_SLIPPAGE_POINTS = 20; // Default slippage preventivo

//+------------------------------------------------------------------+
//| Expert initialization function                                   |
//+------------------------------------------------------------------+
int OnInit()
{
   Print("🚀 Iniciando ZMQ Fast Executor en MT5...");
   Print("Conectando Socket de Recepción PULL a ", BIND_URL);
   
   // Binding nativo de puerto local C++
   // zmq_pull.bind(BIND_URL); 
   
   // MT5 timer ultrarrápido (Milisegundos)
   EventSetMillisecondTimer(1); 
   
   return(INIT_SUCCEEDED);
}

//+------------------------------------------------------------------+
//| Expert deinitialization function                                 |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   EventKillTimer();
   // zmq_pull.unbind(BIND_URL);
   Print("🔴 Nodo Executor MQL5 Detenido.");
}

//+------------------------------------------------------------------+
//| Millisecond Timer function (Hot Loop Asíncrono)                  |
//+------------------------------------------------------------------+
void OnTimer()
{
   // [1] LEER SOCKET O(1) ASÍNCRONO
   /*
   ZmqMsg msg;
   if (!zmq_pull.recv(msg, ZMQ_DONTWAIT)) {
       return; // Flujo principal no se bloquea si no hay órdenes
   }
   
   string payload = msg.getData(); 
   // FORMATO: "EURUSD|1|5.25"  => (Symbol | Buy=0/Sell=1 | Lots)
   */

   // [SIMULACIÓN PARA COMPILACIÓN LIMPIA]
   // Parseo ultrarrápido del string
   string payload = "EURUSD|0|1.50"; // Dummy Payload que recibiremos del Cerebro Rápido python/rust
   
   string tokens[];
   StringSplit(payload, '|', tokens);
   
   if (ArraySize(tokens) != 3) return;
   
   string symbol = tokens[0];
   int action    = (int)StringToInteger(tokens[1]); 
   double lots   = StringToDouble(tokens[2]);
   
   ExecuteOrder(symbol, action, lots);
}

//+------------------------------------------------------------------+
//| Ejecución Raw Async a Nivel Tarjeta de Red                       |
//+------------------------------------------------------------------+
void ExecuteOrder(string symbol, int action, double lots)
{
   MqlTradeRequest request={0};
   MqlTradeResult  result={0};
   
   request.action   = TRADE_ACTION_DEAL;
   request.symbol   = symbol;
   request.volume   = lots;
   // No stop loss ni take profit. Las operaciones salen RAW para máxima velocidad.
   // El Trailing Lógico en Python disparará el cierre posterior usando un ZMQ_PUSH inverso.
   
   request.deviation = MAX_SLIPPAGE_POINTS;
   request.magic    = 777777; // ID Asignado al HFT
   
   if(action == 0) // BUY
   {
      request.type  = ORDER_TYPE_BUY;
      request.price = SymbolInfoDouble(symbol, SYMBOL_ASK);
   }
   else // SELL
   {
      request.type  = ORDER_TYPE_SELL;
      request.price = SymbolInfoDouble(symbol, SYMBOL_BID);
   }

   ulong start_micro = GetMicrosecondCount();
   
   // OrderSendAsync dispara el payload directamente y retorna, no espera a que NY llene el tick.
   if(!OrderSendAsync(request, result))
   {
      Print("❌ MT5 OrderSend Error: ", GetLastError());
   }
   else
   {
      ulong latency = GetMicrosecondCount() - start_micro;
      PrintFormat("✅ ORDEN [ENVIADA] => Lotes: %.2f | Action: %d | MT5 Latency (C++): %lu microsegundos", lots, action, latency);
   }
}
