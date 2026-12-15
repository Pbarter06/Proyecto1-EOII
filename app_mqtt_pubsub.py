import paho.mqtt.client as mqtt 
import json 
import argparse
import threading
import time
from app_udp_sensor import mod_trama


def run_mqtt_demo(broker, port, count, topic_base):
    mensajes_recibidos = []
    cont_alarmas = {"alarmas": 0}

    # Función de callback que se ejecuta cuando se recibe un mensaje 
    def on_message(client, userdata, msg): 
        # Decodificar el mensaje en JSON 
        message = json.loads(msg.payload.decode("utf-8"))
        mensajes_recibidos.append(message)

        print(f'{msg.topic} {message["robot_id"]} {message["seq"]} {message["temp_motor"]}ºC {message["battery"]}% {message["server_status"]}') 

        alarm = False
        if(message["server_status"] == "ALARM_HIGH_TEMP"):
            error = f'{message["temp_motor"]}ºC'
            alarm = True
            cont_alarmas["alarmas"] += 1
        elif(message["server_status"] == "ALARM_LOW_BATTERY"):
            error = f'{message["battery"]}%'
            alarm = True
            cont_alarmas["alarmas"] += 1

        if(alarm):
            print(f'[ALARMA] {message["robot_id"]} {message["seq"]} {message["server_status"]} {error}')

    client = mqtt.Client() 
    client.user_data_set(cont_alarmas)
    client.connect(broker, port, 60)
    client.subscribe(f'{topic_base}/+')
    client.on_message = on_message 

    try:
        while len(mensajes_recibidos) < count or count == 0:
            client.loop(timeout=1.0)
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()

    print(f"[MQTT] Resumen: {len(mensajes_recibidos)} mensajes recibidos, {cont_alarmas['alarmas']} alarmas.")
    return mensajes_recibidos

def run_mqtt_publisher(broker, port, count, topic_base, period=0.5):
    client = mqtt.Client()
    client.connect(broker, port, 60)
    topic = f"{topic_base}/telemetria"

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

    time.sleep(0.1) #Para dar tiempo al suscriptor a conectarse

    try:
        i = 0
        while count == 0 or i < count:
            trama = mod_trama(trama)
            # Añadimos server_status simulado como haría el Bridge
            if trama["temp_motor"] > 40.0:
                trama["server_status"] = "ALARM_HIGH_TEMP"
            elif trama["battery"] < 20.0:
                trama["server_status"] = "ALARM_LOW_BATTERY"
            else:
                trama["server_status"] = "NORMAL"

            client.publish(topic, json.dumps(trama))
            print(f"Enviado seq={trama['seq']} a {topic}")
            i += 1
            time.sleep(period)
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()
    

if __name__ == "__main__":
    #recogida de argumentos de la linea de comandos
    parser = argparse.ArgumentParser(description="Servidor mqtt sub y/o pub de mensajes") 
    parser.add_argument("--port", type=int, default=1883, help="Puerto mqtt de conexion") 
    parser.add_argument("--mode", type=str, default="sub", help="Modo de operación: 'sub' para suscribirse o 'pub' para publicar") #futura implementacion
    parser.add_argument("--topic-base", type=str, default="planta1/celda1/robots", help="Tema base para suscripción o publicación") #futura implementacion
    parser.add_argument("--num-iter", type=int, default=360, help="Tramas por sensor (0 = sin fin)") 
    # los valores quedan en args.port, args.mode y args.topic_base y args.num_iter 
    args = parser.parse_args()

    if args.mode == "sub":
        run_mqtt_demo(broker="127.0.0.1", port=args.port, count=args.num_iter, topic_base=args.topic_base)
    elif args.mode == "pub":
        run_mqtt_publisher(broker="127.0.0.1", port=args.port, count=args.num_iter, topic_base=args.topic_base)
    elif args.mode == "both":
        pub_thread = threading.Thread(
            target=run_mqtt_publisher,
            args=("127.0.0.1", args.port, args.num_iter, args.topic_base),
            daemon=True
        )
        pub_thread.start()
        run_mqtt_demo(broker="127.0.0.1", port=args.port, count=args.num_iter, topic_base=args.topic_base)


    # Mantener la conexión para recibir mensajes mientras queden iteraciones o num_iter == 0
    
