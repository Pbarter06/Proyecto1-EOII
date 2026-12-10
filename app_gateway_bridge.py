import paho.mqtt.client as mqtt 
import json 
import argparse
import socket
from asyncua.sync import Client
from asyncua.sync import Server
from asyncua import ua

def message_udp(socket):

    message, addr = socket.recvfrom(1024)

    return message


def join_ack(message, ack):

    try:
        message_dict = json.loads(message.decode('utf-8'))
        ack_dict = json.loads(ack)
        combined = {**message_dict, **ack_dict}
        return (json.dumps(combined)).encode("utf-8")
    except json.JSONDecodeError:
        print("Error decoding JSON from message or ACK")
        return None

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bridge between different protocols")
    parser.add_argument("--common-host", type=str, default="127.0.0.1", help="Common host")
    parser.add_argument("--udp-port", type=int, default=3000, help="UDP server port")
    parser.add_argument("--tcp-port", type=int, default=5000, help="TCP server port")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT broker port")
    parser.add_argument("--mqtt-topic", type=str, default="planta1/celda1/robots/telemetria", help="MQTT topic")
    parser.add_argument("--num-iter", type=int, default=360, help="Number of iterations for testing")
    parser.add_argument("--opcua-port", type=int, default=4840, help="OPCUA server port" )

    args = parser.parse_args()

    #conexion con udp
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_socket.bind((args.common_host, args.udp_port))

    #conexion con tcp
    tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp_socket.connect((args.common_host, args.tcp_port))

    #conexion con mqtt
    mqtt_client = mqtt.Client()
    mqtt_client.connect(args.common_host, args.mqtt_port, 60)

    #Conexion con opcua Server
    opcua_url = f"{args.common_host}:{args.opcua_port}"
    opcua_uri = "urn:freeopcua:python:server"
    opcua_client = None
    nodos_opcua = {}

    try:
        opcua_client = Client(opcua_url)
        opcua_client.connect()
        idx = opcua_client.get_namespace_index(opcua_uri)
        objects = opcua_client.nodes.objects

        nodos_opcua = {
            "pos_x": objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_x"]),
            "pos_y": objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_y"]),
            "battery": objects.get_child([f"{idx}:Robot1", f"{idx}:Bateria"]),
            "temp_motor": objects.get_child([f"{idx}:Robot1", f"{idx}:TempMotor"]),
            "estado": objects.get_child([f"{idx}:Robot1", f"{idx}:Estado"]),
        }
        print(f"Conectado a servidor OPC UA en {opcua_url}")
    except Exception as e:
        print(f"Aviso: No se pudo conectar al servidor OPC UA ({e}). Continuando sin OPC UA.")
        opcua_client = None


    lector = tcp_socket.makefile("r", encoding="utf-8")
    i = 0
    try:
        while args.num_iter == 0 or i < args.num_iter:
            message = message_udp(udp_socket)
            print(f"[{i}]Received UDP message")

            # Send the message to TCP server
            tcp_socket.sendall((message.decode('utf-8') + '\n').encode('utf-8'))
            print(f"[{i}]Sent message to TCP server")
            ack = lector.readline()
            print(f"[{i}]Received ACK from TCP server")
            combined_message = join_ack(message, ack)
            # Publish the message to MQTT broker
            mqtt_client.publish(args.mqtt_topic, combined_message)
            print(f"[{i}]Published message to MQTT broker: {combined_message}")

            # Escritura en OPC UA ---------------------
            if opcua_client is not None and nodos_opcua:
                try:
                    datos_trama = json.loads(message.decode('utf-8'))
                    datos_ack = json.loads(ack) if ack else {}
                    server_status = datos_ack.get("server_status", "SIN_EVALUAR")

                    nodos_opcua["pos_x"].write_value(float(datos_trama["pos_x"]))
                    nodos_opcua["pos_y"].write_value(float(datos_trama["pos_y"]))
                    nodos_opcua["battery"].write_value(float(datos_trama["battery"]))
                    nodos_opcua["temp_motor"].write_value(float(datos_trama["temp_motor"]))
                    nodos_opcua["estado"].write_value(str(server_status))
                    print(f"[{i}]Written values to OPC UA server")
                except Exception as e:
                    print(f"[{i}]Error writing to OPC UA server: {e}")
            # ----------------------------

                i += 1

    finally:
        if opcua_client is not None:
            try:
                opcua_client.disconnect()
            except Exception:
                pass