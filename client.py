import socket
import threading
import queue
from protocol import send_message, receive_message

HOST = "127.0.0.1"
PORT = 5000

running = True
chat_active = False
chat_finished = threading.Event()

incoming_queue = queue.Queue()


def receiver_loop(sock):
    global running, chat_active

    while running:
        try:
            msg = receive_message(sock)

            if msg is None:
                print("\nConexión cerrada por el servidor.")
                running = False
                chat_finished.set()
                break

            msg_type = msg.get("type")

            if msg_type == "chat":
                print(f"\n{msg['from']}: {msg['message']}")

            elif msg_type == "chat_start":
                chat_active = True
                chat_finished.clear()
                print("\n" + msg["message"])

            elif msg_type == "chat_end":
                chat_active = False
                print("\n" + msg["message"])
                print("Presiona Enter para volver al menú.")
                chat_finished.set()

            elif chat_active and msg_type in ["info", "error", "waiting_executive"]:
                print("\n" + msg["message"])

            else:
                incoming_queue.put(msg)

        except Exception as e:
            print("\nError en recepción:", e)
            running = False
            chat_finished.set()
            break


def wait_message():
    return incoming_queue.get()


def print_operations(msg):
    print("Historial de operaciones:")
    operations = msg.get("operations", [])

    if len(operations) == 0:
        print("No hay registros.")
    else:
        for item in operations:
            print(item)


def print_catalogue(msg):
    print("Catálogo:")
    for product in msg.get("catalogue", []):
        print(product)


def main():
    global running, chat_active

    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect((HOST, PORT))

    listener = threading.Thread(target=receiver_loop, args=(client,), daemon=True)
    listener.start()

    msg = wait_message()
    print(msg["message"])

    send_message(client, {"role": "client"})

    msg = wait_message()
    print(msg["message"])

    while True:
        email = input("Correo: ")
        password = input("Contraseña: ")

        send_message(client, {
            "email": email,
            "password": password
        })

        response = wait_message()

        if response["type"] == "login_failed":
            print(response["message"])
            continue

        if response["type"] == "error":
            print(response["message"])
            running = False
            client.close()
            return

        break

    while running:
        if response.get("type") != "menu":
            print(response.get("message", response))
            response = wait_message()
            continue

        print("\n" + response["message"])
        for option in response["options"]:
            print(option)

        option = input("Ingrese una opción: ")
        send_message(client, {"option": option})

        if option == "1":
            prompt = wait_message()
            print(prompt["message"])

            new_password = input("Nueva contraseña: ")
            send_message(client, {"new_password": new_password})

            result = wait_message()
            print(result["message"])

        elif option == "2":
            result = wait_message()
            print_operations(result)

        elif option == "3":
            result = wait_message()
            print_catalogue(result)

            while True:
                answer = input("¿Desea comprar algo? (s/n): ").strip().lower()

                if answer in ["s", "n"]:
                    break

                print("Respuesta inválida. Escriba solo 's' o 'n'.")

            if answer == "s":
                product = input("Nombre del producto: ")

                while True:
                    quantity = input("Cantidad: ").strip()
                    if quantity.isdigit() and int(quantity) > 0:
                        break
                    print("Cantidad inválida. Debe ingresar un número entero mayor que cero.")

                send_message(client, {
                    "buy": True,
                    "product": product,
                    "quantity": quantity
                })

                result2 = wait_message()
                print(result2["message"])
            else:
                send_message(client, {"buy": False})

        elif option == "6":
            result = wait_message()
            print(result["message"])

            chat_finished.clear()

            print("Cuando el ejecutivo se conecte, escribe normalmente.")
            print("Puedes enviar varios mensajes sin esperar respuesta.")
            print("Para salir del chat escribe /salir.")

            while running:
                text = input("Cliente> ")

                if chat_finished.is_set():
                    # El ejecutivo ya cortó con :disconnect.
                    # Enviamos /salir para desbloquear el loop del servidor.
                    send_message(client, {"message": "/salir"})
                    break

                send_message(client, {"message": text})

                if text == "/salir":
                    break

            # Esperar el siguiente menú que manda el servidor
            response = wait_message()
            continue

        elif option == "4":
            result = wait_message()
            print(result["message"])

            product = input("Producto a devolver: ")

            while True:
                quantity = input("Cantidad a devolver: ").strip()
                if quantity.isdigit() and int(quantity) > 0:
                    break
                print("Cantidad inválida. Debe ingresar un número entero mayor que cero.")

            send_message(client, {
                "product": product,
                "quantity": quantity
            })

            result2 = wait_message()
            print(result2["message"])

        elif option == "5":
            result = wait_message()
            print(result["message"])

        elif option == "7":
            result = wait_message()
            print(result["message"])
            running = False
            break

        else:
            result = wait_message()
            print(result.get("message", result))

        response = wait_message()

    client.close()


if __name__ == "__main__":
    main()