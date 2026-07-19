import requests
import time
import random

# URL de tu backend de FastAPI
URL_RECIBIR = "http://127.0.0.1:8000/rfid/recibir"

# ==========================================
# ⚙️ CONFIGURA TUS DATOS DE PRUEBA AQUÍ
# ==========================================
# Cambia estos códigos por algunos EPC que sepas que SÍ existen en tu Base de Datos
EPCS_MEDICAMENTOS = [
    "C412C292D086", # Cambia esto por un EPC de un producto real
    "B15BCAAF2F1F", 
    "C5899913AB0A"
] 

EPCS_ACTIVOS = [
    "95F64D77A178", # Cambia por el EPC del activo que registraste hace rato
    "123456"
]

# Estos déjalos así, simularán etiquetas que no son tuyas
EPCS_DESCONOCIDOS = [
    "658F79354743", 
    "BASURA-000",
    "95F64D77A178"
]

# Juntamos todas las etiquetas en una bolsa virtual
bolsa_etiquetas = EPCS_MEDICAMENTOS + EPCS_ACTIVOS + EPCS_DESCONOCIDOS

print("🚀 Iniciando Simulador de Antena RFID para Control de Inventario...")
print("Instrucciones:")
print("1. Ve a tu pantalla de React ('Control de Inventario')")
print("2. Dale al botón verde 'Iniciar Escaneo Libre'")
print("------------------------------------------------------")

try:
    while True:
        # Metemos la mano en la bolsa y sacamos una etiqueta al azar
        epc_simulado = random.choice(bolsa_etiquetas)
        
        datos = {
            "epc": epc_simulado,
            "ubicacion": "Simulador de Pasillo"
        }
        
        # Disparamos el código a FastAPI (Como si el ESP32 lo hubiera leído)
        try:
            res = requests.post(URL_RECIBIR, json=datos)
            print(f"📡 Etiqueta escaneada: [ {epc_simulado} ] -> Enviada al ERP")
        except requests.exceptions.ConnectionError:
            print("❌ Error: No se pudo conectar a FastAPI. ¿Está encendido el servidor?")
            
        # Pausa de 1.5 segundos antes de mandar la siguiente
        # (Puedes bajar este número si quieres que lea más rápido)
        time.sleep(1.5)

except KeyboardInterrupt:
    print("\n🛑 Simulador detenido por el usuario.")