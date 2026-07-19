import asyncio
import websockets
import json
import math
import requests
import random
import urllib.parse

# Configuración del servidor
API_URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000/ws/tracker"

CENTRO_LAT = -25.2867
CENTRO_LNG = -57.6333

# =====================================================================
# ⚠️ TUS DATOS REALES (PON AQUÍ ALGUNOS EPCs DE TU BASE DE DATOS) ⚠️
# Puedes poner la cantidad que quieras. Si pones 2, React mostrará 2 unidades.
# =====================================================================
EPCS_CAMION_A = [
    "9487A6A9DE66", 
    "45DE53E5FD56",
    "B95CE2B9A3B3"
]

EPCS_CAMION_B = [
    "PEGA_AQUI_UN_EPC_REAL_3",
    "PEGA_AQUI_UN_EPC_REAL_4",
    "PEGA_AQUI_UN_EPC_REAL_5"
]

EPCS_CAMION_C = [
    "PEGA_AQUI_UN_EPC_REAL_6"
]
# =====================================================================

DISPOSITIVOS = [
    {"id": "Unidad de Transporte 01", "nombre": "Camión Frigorífico A (Vacunas)"},
    {"id": "Unidad de Transporte 02", "nombre": "Furgón B (Simulación Robo)"},
    {"id": "Unidad de Transporte 03", "nombre": "Patrulla C (Intrusos)"},
]

def registrar_dispositivos():
    print("Registrando dispositivos...")
    for d in DISPOSITIVOS:
        try:
            requests.post(f"{API_URL}/hardware/registrar", json={"device_id": d["id"], "nombre": d["nombre"]})
            print(f"✅ {d['id']} registrado.")
        except: 
            print(f"❌ Error en {d['id']} (Tal vez ya estaba registrado, ignorando...)")

async def simular_movimiento(device_id):
    device_id_seguro = urllib.parse.quote(device_id)
    uri = f"{WS_URL}/{device_id_seguro}"
    bateria = 100
    paso = 0 
    
    async with websockets.connect(uri) as websocket:
        print(f"📡 {device_id} transmitiendo GPS y etiquetas RFID reales...")
        
        while True:
            # 1. LÓGICA DE MOVIMIENTO
            if device_id == "Unidad de Transporte 01":
                radio = 0.005 
                lat = CENTRO_LAT + (radio * math.cos(math.radians(paso)))
                lng = CENTRO_LNG + (radio * math.sin(math.radians(paso)))
                paso += 5 
                
            elif device_id == "Unidad de Transporte 02":
                amplitud = 0.008 
                lat = CENTRO_LAT + (amplitud * math.sin(math.radians(paso)))
                lng = CENTRO_LNG 
                paso += 3 

            elif device_id == "Unidad de Transporte 03":
                dist = 0.006
                if 0 <= (paso % 360) < 90:
                    lat, lng = CENTRO_LAT + dist, CENTRO_LNG + (dist * (paso % 90) / 90)
                elif 90 <= (paso % 360) < 180:
                    lat, lng = CENTRO_LAT + dist - (dist * (paso % 90) / 90), CENTRO_LNG + dist
                elif 180 <= (paso % 360) < 270:
                    lat, lng = CENTRO_LAT, CENTRO_LNG + dist - (dist * (paso % 90) / 90)
                else:
                    lat, lng = CENTRO_LAT + (dist * (paso % 90) / 90), CENTRO_LNG
                paso += 4 

            # 2. ASIGNACIÓN DE CARGA SEGÚN EL VEHÍCULO
            epcs_generados = []

            if device_id == "Unidad de Transporte 01":
                # Este camión lleva su lista completa sin perder nada
                epcs_generados = EPCS_CAMION_A.copy()
                # Simulamos que la antena lee cada caja 10 veces por error (Para probar tu deduplicación)
                epcs_generados = epcs_generados * 10 
                
            elif device_id == "Unidad de Transporte 02":
                # Simulamos robo: Vamos acortando la lista con el tiempo
                elementos_restantes = max(1, len(EPCS_CAMION_B) - (paso // 15))
                epcs_generados = EPCS_CAMION_B[:elementos_restantes]
                
            elif device_id == "Unidad de Transporte 03":
                epcs_generados = EPCS_CAMION_C.copy()
                # De vez en cuando metemos códigos inventados para probar las alertas de "Desconocidos"
                if random.random() > 0.5: 
                    epcs_generados.append(f"INTRUSO-{random.randint(1000,9999)}")

            # 3. ENVIAR DATOS
            if bateria > 10: bateria -= 0.01
            
            payload = {
                "device_id": device_id,
                "lat": lat,
                "lng": lng,
                "bateria": int(bateria),
                "epcs_abordo": epcs_generados
            }
            
            await websocket.send(json.dumps(payload))
            await asyncio.sleep(1)

async def main():
    registrar_dispositivos()
    await asyncio.gather(*[simular_movimiento(d["id"]) for d in DISPOSITIVOS])

if __name__ == "__main__":
    asyncio.run(main())