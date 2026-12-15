import random
import time
from datetime import datetime
import argparse
import json 
import socket

def mod_trama(trama: dict)-> dict:

    #actualizacion de "seq"
    trama["seq"] += 1 

    #actualizacion de "timestamp"
    trama["timestamp"] = datetime.now().isoformat()

    #actualizacion de "battery", "temp_motor" y "pos_x", "pos_y" en funcion del estado del robot
    if trama["status"] == "CHARGING":
        trama["battery"] = min(trama["battery"] + 2, 100)
        trama["temp_motor"] = max(trama["temp_motor"] - 0.1, 30)
    elif trama["status"] == "MOVING":
        trama["battery"] = max(trama["battery"] - 2, 0)
        movex = random.randint(-1, 1)
        movey = random.randint(-1, 1)
        if trama["pos_x"] + movex >= 0 and trama["pos_x"] + movex <= 10:
            trama["pos_x"] += movex
        if trama["pos_y"] + movey >= 0 and trama["pos_y"] + movey <= 10:
            trama["pos_y"] += movey

        vtemp = random.choice([-0.15, 0.35])
        if(trama["temp_motor"] + vtemp >= 30 and trama["temp_motor"] + vtemp <= 45):
            trama["temp_motor"] = round(trama["temp_motor"] + vtemp, 2) #se anade round para evitar problemas de precision
    else: #status = "IDLE"
        
        if trama["temp_motor"] - 0.15 >= 30:
            trama["temp_motor"] -= 0.15
        

    #actualizacion de "status" en funcion del nivel de bateria y de la probabilidad de cambio de estado (0.2 para IDLe)
    if trama["battery"] < 15:
        trama["status"] = "CHARGING"
    elif trama["status"] == "CHARGING" and trama["battery"] >= 95:
        trama["status"] = "MOVING"
    #seleccion MOVING o IDLE con probabilidad de 0.8 y 0.2 respectivamente
    if trama["status"] == "MOVING" or trama["status"] == "IDLE":
        if random.random() < 0.2:
            trama["status"] = "IDLE"
        else:
            trama["status"] = "MOVING"

    return trama

def run_udp_sensor(port=3000, num_iter=360, scada_port= 0, period=0.5):
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_address = ('127.0.0.1', port)
    scada_address = ('127.0.0.1', scada_port) if scada_port > 0 else None

    #Inicio conexion puerto UDP
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_address = ('localhost', args.port)
    #Fin conexion puerto UDP

    #Inicialización de variables
    random.seed(datetime.now().timestamp())
    n_iter = 0
    trama = {
        "robot_id": "ROBOT_AGV_01",
        "seq": -1,
        "timestamp": None,
        "pos_x": 5, 
        "pos_y": 5, 
        "battery": 100,
        "temp_motor": 35,
        "status": "MOVING"
    }
    #Fin inicialización de variables
    try: 
        while n_iter < args.num_iter or args.num_iter == 0:
            time_before = time.time()
            trama = mod_trama(trama)

            #Inicio envio del json codificado en UTF-8
            message_json = json.dumps(trama)
            udp_socket.sendto(message_json.encode('utf-8'), server_address)
            if scada_address:
                udp_socket.sendto(message_json.encode('utf-8'), scada_address)
            #Fin envio de datos
            n_iter += 1
            time_after = time.time()
            time.sleep(max(0, args.period - (time_after - time_before)))
    finally:
        udp_socket.close()

if __name__ == "__main__":

    #recogida de argumentos de la linea de comandos
    parser = argparse.ArgumentParser(description="Servidor UDP simulador de sensor (EOII)") 
    parser.add_argument("--port", type=int, default=3000, help="Puerto UDP de conexion") 
    parser.add_argument("--scada-port", type=int, default=0, help="Puerto UDP de conexion")
    parser.add_argument("--num-iter", type=int, default=360, help="Tramas por sensor (0 = sin fin)")
    parser.add_argument("--period", type=float, default=0.5, help="Segundos entre envíos, 0.5 por defecto") 
    # los valores quedan en args.port, args.scada_port y args.num_iter 
    args = parser.parse_args() 

    run_udp_sensor(port=args.port, num_iter=args.num_iter, scada_port=args.scada_port, period=args.period)
