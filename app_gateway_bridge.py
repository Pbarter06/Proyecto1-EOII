import argparse
import json
import socket
import paho.mqtt.client as mqtt
from asyncua.sync import Client


class DataGatewayBridge:
    def __init__(self, udp_port=3000, tcp_port=5000, num_iter=360, mqtt_port=1883, opcua_port=4840, host="127.0.0.1"):
        self.host = host
        self.udp_port = udp_port
        self.tcp_port = tcp_port
        self.num_iter = num_iter
        self.mqtt_port = mqtt_port
        self.opcua_port = opcua_port

        self.mqtt_topic = "planta1/celda1/robots/AGV01"
        self.opcua_uri = "urn:freeopcua:python:server"

        self.udp_socket = None
        self.tcp_socket = None
        self.tcp_reader = None
        self.mqtt_client = None
        self.opcua_client = None
        self.nodos_opcua = {}

    def _init_connections(self):
        # 1. Socket UDP
        self.udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp_socket.bind((self.host, self.udp_port))

        # 2. Conexión TCP persistente
        self._connect_tcp()

        # 3. Conexión MQTT persistente
        self.mqtt_client = mqtt.Client()
        try:
            self.mqtt_client.connect(self.host, self.mqtt_port, 60)
            self.mqtt_client.loop_start()
            print(f"[MQTT] Conectado al bróker en {self.host}:{self.mqtt_port}")
        except Exception as e:
            print(f"[MQTT] Aviso: Bróker no disponible al iniciar ({e}). Continuando sin MQTT.")

        # 4. Conexión OPC UA persistente
        self._connect_opcua()

    def _connect_tcp(self):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2.0)
            sock.connect((self.host, self.tcp_port))
            self.tcp_socket = sock
            self.tcp_reader = self.tcp_socket.makefile("r", encoding="utf-8")
            print(f"[TCP] Conectado al servidor en {self.host}:{self.tcp_port}")
        except Exception as e:
            print(f"[TCP] Aviso: Servidor TCP no disponible ({e}).")
            self.tcp_socket = None
            self.tcp_reader = None

    def _connect_opcua(self):
        opcua_url = f"opc.tcp://{self.host}:{self.opcua_port}/freeopcua/server/"
        try:
            client = Client(opcua_url)
            client.connect()
            idx = client.get_namespace_index(self.opcua_uri)
            objects = client.nodes.objects

            self.nodos_opcua = {
                "pos_x": objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_x"]),
                "pos_y": objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_y"]),
                "battery": objects.get_child([f"{idx}:Robot1", f"{idx}:Bateria"]),
                "temp_motor": objects.get_child([f"{idx}:Robot1", f"{idx}:TempMotor"]),
                "estado": objects.get_child([f"{idx}:Robot1", f"{idx}:Estado"]),
            }
            self.opcua_client = client
            print(f"[OPC UA] Conectado a servidor en {opcua_url}")
        except Exception as e:
            print(f"[OPC UA] Aviso: No se pudo conectar al servidor OPC UA ({e}). Continuando sin OPC UA.")
            self.opcua_client = None
            self.nodos_opcua = {}

    def _query_tcp(self, raw_message_str):
        if self.tcp_socket is None:
            self._connect_tcp()

        if self.tcp_socket is None:
            return {"server_status": "SIN_EVALUAR"}

        try:
            self.tcp_socket.sendall((raw_message_str + "\n").encode("utf-8"))
            ack_line = self.tcp_reader.readline()

            if not ack_line:
                raise ConnectionResetError("El servidor TCP cerró la conexión")

            ack_dict = json.loads(ack_line)

            if (
                ack_dict.get("status") == "NACK"
                or ack_dict.get("ack") == "NACK"
                or ack_dict.get("server_status") == "NACK"
            ):
                print("[TCP] Servidor respondió NACK.")
                return {"server_status": "SIN_EVALUAR"}

            return {"server_status": ack_dict.get("server_status", "SIN_EVALUAR")}

        except Exception as e:
            print(f"[TCP] Error comunicando con servidor TCP ({e}). Marcando SIN_EVALUAR.")
            try:
                self.tcp_socket.close()
            except Exception:
                pass
            self.tcp_socket = None
            self.tcp_reader = None
            return {"server_status": "SIN_EVALUAR"}

    def _publish_mqtt(self, payload_dict):
        if self.mqtt_client is None:
            return
        try:
            payload_bytes = json.dumps(payload_dict).encode("utf-8")
            info = self.mqtt_client.publish(self.mqtt_topic, payload_bytes, qos=1)
            if info.rc != mqtt.MQTT_ERR_SUCCESS:
                print(f"[MQTT] Aviso: No se pudo publicar (código {info.rc}).")
        except Exception as e:
            print(f"[MQTT] Error al publicar en bróker ({e}).")

    def _write_opcua(self, combined_dict):
        if self.opcua_client is None or not self.nodos_opcua:
            return
        try:
            self.nodos_opcua["pos_x"].write_value(float(combined_dict["pos_x"]))
            self.nodos_opcua["pos_y"].write_value(float(combined_dict["pos_y"]))
            self.nodos_opcua["battery"].write_value(float(combined_dict["battery"]))
            self.nodos_opcua["temp_motor"].write_value(float(combined_dict["temp_motor"]))
            self.nodos_opcua["estado"].write_value(str(combined_dict["server_status"]))
        except Exception as e:
            print(f"[OPC UA] Error escribiendo en servidor OPC UA ({e}).")
            try:
                self.opcua_client.disconnect()
            except Exception:
                pass
            self.opcua_client = None
            self.nodos_opcua = {}

    def start_bridge(self):
        self._init_connections()
        i = 0
        try:
            while self.num_iter == 0 or i < self.num_iter:
                data, _ = self.udp_socket.recvfrom(1024)
                raw_str = data.decode("utf-8").strip()

                try:
                    message_dict = json.loads(raw_str)
                except json.JSONDecodeError:
                    print(f"[{i}] Trama UDP inválida (no es JSON), ignorando.")
                    continue

                # Paso 3: Consultar TCP
                status_dict = self._query_tcp(raw_str)
                combined_dict = {**message_dict, **status_dict}

                # Paso 4: Publicar en MQTT
                self._publish_mqtt(combined_dict)

                # Paso 5: Escribir en OPC UA
                self._write_opcua(combined_dict)

                print(f"[{i}] Trama procesada: {combined_dict}")
                i += 1
        finally:
            self.close()

    def close(self):
        if self.udp_socket:
            self.udp_socket.close()
        if self.tcp_reader:
            self.tcp_reader.close()
        if self.tcp_socket:
            self.tcp_socket.close()
        if self.mqtt_client:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
        if self.opcua_client:
            try:
                self.opcua_client.disconnect()
            except Exception:
                pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bridge between different protocols")
    parser.add_argument("--udp-port", type=int, default=3000, help="UDP server port")
    parser.add_argument("--tcp-port", type=int, default=5000, help="TCP server port")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT broker port")
    parser.add_argument("--opcua-port", type=int, default=4840, help="OPC UA server port")
    parser.add_argument("--num-iter", type=int, default=360, help="Number of iterations for testing")

    args = parser.parse_args()

    bridge = DataGatewayBridge(
        udp_port=args.udp_port,
        tcp_port=args.tcp_port,
        num_iter=args.num_iter,
        mqtt_port=args.mqtt_port,
        opcua_port=args.opcua_port,
    )
    bridge.start_bridge()