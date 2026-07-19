import requests
import time

# Configuración del servidor
URL = "http://127.0.0.1:8000/ampollas/"

# Lista de EPCs que sacamos de tu Guía de Despacho #8
# Puedes ir agregando todos los que ves en la imagen
epcs_a_recibir = [
    "968B944FD326",
    "30B1BC42DCB8",
    "45FAA6094E41",
    "B95CE2B9A3B3",
    "341457BAA03F",
    "A143A3C8DA7E",
    "739888410BCB",
    "41D75FDDA632",
    "74382138D5E5",
    "EQN3UY8TQ7PTQ2HO",
    "Y7X9LAORIP86S8ZC",
    "V83125TEII5LRHO3",
    "OCFIU1QLTH61H9NS"
]

def simular_recepcion():
    print(f"🚀 Iniciando simulación de recepción para {len(epcs_a_recibir)} ampollas...")
    print("⚠️  Asegúrate de haber dado clic en 'Recibir' en la web antes de continuar.\n")
    
    for epc in epcs_a_recibir:
        payload = {"epc": epc}
        try:
            response = requests.post(URL, json=payload)
            if response.status_code == 200:
                data = response.json()
                if data["status"] == "recepcion_confirmada":
                    print(f"✅ Confirmado: {epc}")
                elif data["status"] == "ya_estaba_recibida":
                    print(f"🟡 Ya procesado: {epc}")
                else:
                    print(f"❌ Error en {epc}: {data.get('detalle', 'Desconocido')}")
            else:
                print(f"🚫 Error de servidor en {epc}: {response.status_code}")
                
        except Exception as e:
            print(f"🔥 Error de conexión: {e}")
            break
        
        # Simulamos un pequeño retraso entre lecturas del sensor
        time.sleep(1)

    print("\n🏁 Proceso terminado. Revisa tu Guía de Despacho en la web.")

if __name__ == "__main__":
    simular_recepcion()