import paho.mqtt.client as mqtt 
import json 
import argparse
import socket
#from asyncua.sync import Client
# from asyncua.sync import Server
# from asyncua import ua

def message_udp(socket):

    message, addr = socket.recvfrom(1024)

    return message


def join_ack(message, ack):

    try:
        message_dict = json.loads(message.decode("utf-8"))
        ack_dict = json.loads(ack.decode("utf-8"))
        combined = {**message_dict, **ack_dict}
        return json.dumps(combined).encode("utf-8")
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
    #Falta el opcua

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

    #Conexion con opcua
    i = 0
    while args.num_iter == 0 or i < args.num_iter:
        message = message_udp(udp_socket)
        print(f"Received UDP message: {message}")

        # Send the message to TCP server
        #TODO: Implementar lo de coger los mensajes completos con \n y tal
        tcp_socket.sendall(message)
        print(f"Sent message to TCP server: {message}")
        ack = tcp_socket.recv(1024)
        print(f"Received ACK from TCP server: {ack}")
        combined_message = join_ack(message, ack)


        # Publish the message to MQTT broker
        mqtt_client.publish(args.mqtt_topic, combined_message)
        print(f"Published message to MQTT broker: {combined_message}")

        i += 1
    