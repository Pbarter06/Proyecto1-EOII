import time
import argparse
from asyncua.sync import Server
from asyncua import ua

def run_opcua_server(port=4840, runtime_sec=0):
    # configuramos el servidor
    server = Server()
    server.set_endpoint(f"opc.tcp://127.0.0.1:{port}/freeopcua/server/")

    # configuramos nuestro namespace
    uri = "urn:freeopcua:python:server"
    idx = server.register_namespace(uri)
    print(f"Espacio de nombres registrado: {uri} con índice: {idx}")

# Espacio de direcciones --------------------------------------

    #PLANTA INDUSTRIAL 
    obj_planta = server.nodes.objects.add_object(idx, "PlantaIndustrial")

    planta_temp = obj_planta.add_variable(idx, "Temperatura", 20.0)
    planta_temp.set_writable()

    #ROBOT1
    obj_rob1 = server.nodes.objects.add_object(idx, "Robot1")

    rob1_posx = obj_rob1.add_variable(idx, "R1Pos_x",0.0)
    rob1_posy = obj_rob1.add_variable(idx, "R1Pos_y", 0.0)
    rob1_bateria = obj_rob1.add_variable(idx, "Bateria", 100.0)
    rob1_temp_motor = obj_rob1.add_variable(idx, "TempMotor", 0.0)
    rob1_estado = obj_rob1.add_variable(idx, "Estado", "SIN_DATOS")

    # damos permiso de escritura a las variables
    rob1_posx.set_writable()
    rob1_posy.set_writable()
    rob1_bateria.set_writable()
    rob1_temp_motor.set_writable()
    rob1_estado.set_writable()
    
# FIN Espacio de direcciones --------------------------------------

    server.start()

    try:
        ini = time.time()
        while True:
            if runtime_sec > 0 and (time.time() - ini) >= runtime_sec: 
                print("Tiempo de ejecución alcanzado")
                break
            time.sleep(0.2)
    finally:
    # cerrar conexion
        server.stop()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor OPC UA del sistema AGV (EOII)")
    parser.add_argument("--port", type=int, default=4840, help="Puerto TCP del servidor OPC UA")
    parser.add_argument("--runtime", type=int, default=0, help="Segundos activo (0 = hasta Ctrl+C)")
    args = parser.parse_args()

    run_opcua_server(port=args.port, runtime_sec=args.runtime)