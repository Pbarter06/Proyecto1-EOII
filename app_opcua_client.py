
import argparse
import math
import random
import time

from asyncua.sync import Client

def run_opcua_client(port = 4840, num_iter = 360):

    uri = "urn:freeopcua:python:server"
    estados_leidos = []
    estado_anterior = None

    with Client(f"opc.tcp://127.0.0.1:{port}/freeopcua/server/") as client:
        client.load_data_type_definitions()
        print("Objects node is: ", client.nodes.objects)
        print("Children of root are: ", client.nodes.root.get_children())

        idx = client.get_namespace_index(uri)
        objects = client.nodes.objects

        nodo_temp_amb = objects.get_child([f"{idx}:PlantaIndustrial", f"{idx}:Temperatura"])
        nodo_posx = objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_x"])
        nodo_posy = objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_y"])
        nodo_bateria = objects.get_child([f"{idx}:Robot1", f"{idx}:Bateria"])
        nodo_temp_motor = objects.get_child([f"{idx}:Robot1", f"{idx}:TempMotor"])
        nodo_estado = objects.get_child([f"{idx}:Robot1", f"{idx}:Estado"])


        iteracion = 0
        while num_iter == 0 or iteracion < num_iter:
            #simular temp
            temp_amb = round(22.0 + 2.0 * math.sin(iteracion * 0.1) + random.uniform(-0.3, 0.3), 2)
            nodo_temp_amb.write_value(float(temp_amb))


            #variables de ROBOT1
            pos_x = nodo_posx.read_value()
            pos_y = nodo_posy.read_value()
            bateria = nodo_bateria.read_value()
            temp_motor = nodo_temp_motor.read_value()
            estado = str(nodo_estado.read_value())

            estados_leidos.append(estado)

            if estado_anterior is not None and estado != estado_anterior:
                print(f"Robot1: {estado_anterior} -> {estado}")
            estado_anterior = estado


            marca_alarma = "ALARMA" if estado.startswith("ALARM_") else ""
            print(
                f"[{iteracion}] TempAmb={temp_amb:.2f}°C | "
                f"Pos=({pos_x:.2f}, {pos_y:.2f}) | Bat={bateria:.1f}% | "
                f"TempMotor={temp_motor:.1f}°C | Estado={estado}{marca_alarma}"
            )
            iteracion += 1
            time.sleep(0.5)
    return estados_leidos


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor OPC UA del sistema AGV (EOII)")
    parser.add_argument("--port", type=int, default=4840, help="Puerto TCP del servidor OPC UA")
    parser.add_argument("--num-iter", type=int, default=360, help="Tramas por cliente (0 = sin fin)")
    args = parser.parse_args()

    run_opcua_client(port=args.port, num_iter=args.num_iter)
