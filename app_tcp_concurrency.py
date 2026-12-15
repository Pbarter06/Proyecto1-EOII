from datetime import datetime
import argparse
import json
import socket
import threading
import time
from app_udp_sensor import mod_trama

#Funcion evaluacion del estado del robot
def evaluate_status(trama: dict) -> str:

    if trama["temp_motor"] > 40:
        return "ALARM_HIGH_TEMP"
    elif trama["battery"] < 20:
        return "ALARM_LOW_BATTERY"
    else:
        return "NORMAL"

#Funcion de envio dinamica en funcion del socket
def send_json(conn: socket.socket, data: dict):
    conn.sendall((json.dumps(data) + "\n").encode("utf-8"))


#Clase principal del server TCP
class MultithreadedTCPApp:
    def __init__(self, port=5000, num_iter=360, process_delay=0.0):
        self.port = port
        self.num_iter = num_iter
        self.process_delay = process_delay

    def client_handler_thread(self, conn: socket.socket, addr):
        """
        Ejecutado por cada hilo de atención (uno por cliente).
        Atiende hasta self.num_iter tramas (o sin fin si num_iter == 0).
        """
        print(f"Nuevo cliente conectado desde {addr}")
        tramas_atendidas = 0

        # Usamos 'with' para asegurar que al salir se cierran tanto el fichero como el socket
        with conn, conn.makefile("r", encoding="utf-8") as lector:
            for l in lector:

                if self.num_iter > 0 and tramas_atendidas >= self.num_iter:
                    break

                if self.process_delay > 0:
                    time.sleep(self.process_delay)

                try:
                    trama = json.loads(l)
                    server_status = evaluate_status(trama)
                    ACK = {
                        "status": "ACK",
                        "robot_id": trama["robot_id"],
                        "seq": trama["seq"],
                        "server_status": server_status
                    }
                    send_json(conn, ACK)
                    print(f"[{tramas_atendidas}] Mensaje recibido y enviado")
                
                except json.JSONDecodeError:
                    NACK = {
                        "status": "NACK",
                        "reason": "INVALID_JSON"
                    }
                    send_json(conn, NACK)

                tramas_atendidas += 1

        print(f"Cliente {addr} desconectado ({tramas_atendidas} tramas).")

    def run_application(self):
        """
        Ejecutado por el hilo principal.
        Abre el socket de escucha y lanza un Thread por cada cliente que llega.
        """
        server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_sock.bind(('127.0.0.1', self.port))
        server_sock.listen()
        print(f"[TCP] Servidor escuchando en 127.0.0.1('localhost'):{self.port}...")

        try:
            while True:
                conn, addr = server_sock.accept()
                hilo = threading.Thread(target=self.client_handler_thread, args=(conn, addr))
                hilo.start()
        except KeyboardInterrupt:
            print("\n[TCP] Servidor detenido.")
        finally:
            server_sock.close()

# 4. CLIENTE DE PRUEBA INTERNO (para --self-test)
def run_self_test_client(port: int, num_iter: int, client_id: int):
    conexion = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    conexion.connect(('127.0.0.1', port))

    i = 0
    trama = {
        "robot_id": f"ROBOT_AGV_PRUEBA_{client_id}",
        "seq": -1,
        "timestamp": None,
        "pos_x": 5,
        "pos_y": 5,
        "battery": 100,
        "temp_motor": 35,
        "status": "MOVING"
    }

    with conexion, conexion.makefile("r", encoding="utf-8") as lector:
        while num_iter == 0 or i < num_iter:
            trama = mod_trama(trama)
            send_json(conexion, trama)

            linea = lector.readline()
            if not linea:  # El servidor cerró la conexión
                break

            try:
                respuesta = json.loads(linea)
                print(f"[CLIENTE {client_id}] Recibido ACK: {respuesta}")
            except json.JSONDecodeError:
                print(f"[CLIENTE {client_id}] Error: respuesta inválida del servidor")

            i += 1
        


    """Se conecta al servidor, envía 'num_iter' tramas de prueba con '\n' y lee sus ACKs."""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor TCP concurrente de control (EOII)")
    parser.add_argument("--port", type=int, default=5000, help="Puerto TCP de escucha")
    parser.add_argument("--num-iter", type=int, default=360, help="Tramas por cliente (0 = sin fin)")
    parser.add_argument("--self-test", action="store_true", help="Lanza clientes internos de prueba")
    parser.add_argument("--clients", type=int, default=1, help="Número de clientes en --self-test")
    parser.add_argument("--process-delay", type=float, default=0.0, help="Retardo simulado por trama (s)")
    args = parser.parse_args()

    app = MultithreadedTCPApp(port=args.port, num_iter=args.num_iter, process_delay=args.process_delay)

    if args.self_test:
        servidor_hilo = threading.Thread(target=app.run_application, daemon=True)
        servidor_hilo.start()

        time.sleep(0.2)  # Espera un instante para que el servidor arranque
        
        clientes = []
        for i in range(args.clients):
            cliente_hilo = threading.Thread(target=run_self_test_client, args=(args.port, args.num_iter, i), daemon=True)
            cliente_hilo.start()
            clientes.append(cliente_hilo)
        for cliente in clientes:
            cliente.join()
    else:
        app.run_application()













