import requests
import random
import time

def iniciar_lectura_continua():
    url = "http://127.0.0.1:8000/ampollas/"
    print("📡 Lector RFID iniciado...")
    print("Presiona Ctrl+C para detener la antena.")
    
    try:
        count = 0
        while True:
            # Simulamos que una ampolla pasa por la antena
            # Generamos un EPC aleatorio de 12 caracteres (Hexadecimal)
            epc = "".join(random.choices("0123456789ABCDEF", k=12))
            
            # SOLO enviamos el EPC
            data = {"epc": epc}
            
            try:
                response = requests.post(url, json=data)
                
                if response.status_code == 200:
                    info = response.json()
                    print(f"✅ Tag leído: {epc} -> Vinculado a Lote: {info.get('lote_vinculado')}")
                    count += 1
                else:
                    # Si el servidor responde 400 es porque no hay lote activo
                    print(f"❌ Error: {response.json().get('detail')}")
                    
            except Exception as e:
                print(f"⚠️ Error de conexión: {e}")
            
            # Simula una pausa entre lecturas de 0.5 segundos
            time.sleep(0.5)
            
    except KeyboardInterrupt:
        print(f"\n🛑 Lectura finalizada. Total procesado: {count} tags.")

if __name__ == "__main__":
    iniciar_lectura_continua()