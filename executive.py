import socket
import threading
from protocol import send_message, receive_message

HOST = "127.0.0.1"
PORT = 5000

running = True


def listen_to_server(sock):
    global running

    while running:
        try:
            msg = receive_message(sock)

            if msg is None:
                print("\nConexión cerrada por el servidor.")
                running = False
                break

            msg_type = msg.get("type")

            if msg_type == "chat":
                print(f"\n{msg['from']}: {msg['message']}")

            elif msg_type == "status":
                print(f"\nClientes conectados: {msg['clients_count']}")
                print(f"Clientes esperando ejecutivo: {msg['waiting_count']}")
                print("Cola de espera:", msg["waiting_clients"])

            elif msg_type == "details":
                print("\nClientes conectados:")

                if not msg["details"]:
                    print("No hay clientes conectados.")
                else:
                    for item in msg["details"]:
                        print(
                            f"- {item['name']} | {item['email']} | "
                            f"Última acción: {item['last_action']}"
                        )

            elif msg_type == "history":
                print(f"\nHistorial del cliente {msg['client_email']}:")

                if not msg["history"]:
                    print("Sin historial.")
                else:
                    for item in msg["history"]:
                        print(item)

            elif msg_type == "operations":
                print(f"\nOperaciones del cliente {msg.get('client_email', '')}:")

                if not msg["operations"]:
                    print("Sin operaciones.")
                else:
                    for item in msg["operations"]:
                        print(item)

            elif msg_type == "catalogue":
                print("\nCatálogo:")

                for product in msg["catalogue"]:
                    print(product)

            elif msg_type == "info":
                print("\n" + msg["message"])

            elif msg_type == "error":
                print("\nERROR:", msg["message"])

        except:
            running = False
            break


def main():
    global running

    executive = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    executive.connect((HOST, PORT))

    msg = receive_message(executive)
    print(msg["message"])

    send_message(executive, {"role": "executive"})

    msg = receive_message(executive)
    print(msg["message"])

    while True:
        email = input("Correo: ")
        password = input("Contraseña: ")
        code = input("Código 2FA: ")

        send_message(executive, {
            "email": email,
            "password": password,
            "code": code
        })

        response = receive_message(executive)

        if response["type"] == "login_failed":
            print(response["message"])
            continue

        if response["type"] == "error":
            print(response["message"])
            executive.close()
            return

        break

    print(response["message"])

    listener = threading.Thread(
        target=listen_to_server,
        args=(executive,),
        daemon=True
    )
    listener.start()

    print("\nComandos disponibles:")
    print(":status")
    print(":details")
    print(":connect")
    print(":history")
    print(":operations")
    print(":catalogue")
    print(":buy [carta] [precio]")
    print(":publish [carta] [precio] [cantidad]")
    print(":disconnect")
    print(":exit")
    print("Si escribes algo sin ':' mientras atiendes a un cliente, se enviará como mensaje.")

    while running:
        command = input("Ejecutivo> ")
        send_message(executive, {"command": command})

        if command.strip() == ":exit":
            running = False
            break

    executive.close()


if __name__ == "__main__":
    main()