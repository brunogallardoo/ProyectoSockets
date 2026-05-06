import socket
import threading
from datetime import datetime

from auth import authenticate_client, authenticate_executive
from protocol import send_message, receive_message
from database import load_data, save_data

HOST = "127.0.0.1"
PORT = 5000

CLIENTS_FILE = "data/clients.json"
CATALOGUE_FILE = "data/catalogue.json"
LOGS_FILE = "data/logs.json"

lock = threading.Lock()

# email -> {"name": ..., "conn": ..., "last_action": ...}
connected_clients = {}

# email -> {"name": ...}
connected_executives = {}

# lista de emails de clientes esperando ejecutivo
waiting_clients = []

# executive_email -> client_email
active_sessions = {}

# client_email -> executive_email
client_to_executive = {}


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log_action(user, role, action):
    with lock:
        logs = load_data(LOGS_FILE)
        logs.append({
            "timestamp": now_str(),
            "user": user,
            "role": role,
            "action": action
        })
        save_data(LOGS_FILE, logs)


def load_clients():
    clients = load_data(CLIENTS_FILE)
    for client in clients:
        if "history" not in client:
            client["history"] = []
        if "operations" not in client:
            client["operations"] = []
        if "last_action" not in client:
            client["last_action"] = "ninguna"
    return clients


def save_clients(clients):
    save_data(CLIENTS_FILE, clients)


def find_client_by_email(email):
    clients = load_clients()
    for client in clients:
        if client["email"] == email:
            return client
    return None


def update_client_last_action(email, action):
    with lock:
        clients = load_clients()
        for client in clients:
            if client["email"] == email:
                client["last_action"] = action
                break
        save_clients(clients)

        if email in connected_clients:
            connected_clients[email]["last_action"] = action


def append_client_history(email, description):
    with lock:
        clients = load_clients()
        for client in clients:
            if client["email"] == email:
                client["history"].append({
                    "date": now_str(),
                    "description": description
                })
                break
        save_clients(clients)


def append_client_operation(email, op_type, product=None, quantity=1, price=None, status=None):
    with lock:
        clients = load_clients()
        for client in clients:
            if client["email"] == email:
                operation = {
                    "date": now_str(),
                    "type": op_type
                }
                if product is not None:
                    operation["product"] = product
                if quantity is not None:
                    operation["quantity"] = quantity
                if price is not None:
                    operation["price"] = price
                if status is not None:
                    operation["status"] = status
                client["operations"].append(operation)
                break
        save_clients(clients)


def change_password(email, new_password):
    with lock:
        clients = load_clients()
        for client in clients:
            if client["email"] == email:
                client["password"] = new_password
                client["last_action"] = "Cambio de contraseña"
                client["history"].append({
                    "date": now_str(),
                    "description": "Cambio de contraseña"
                })
                save_clients(clients)

                if email in connected_clients:
                    connected_clients[email]["last_action"] = "Cambio de contraseña"
                return True
    return False


def get_client_history(email):
    client = find_client_by_email(email)
    return client["history"] if client else []


def get_client_operations(email):
    client = find_client_by_email(email)
    return client["operations"] if client else []


def get_catalogue():
    return load_data(CATALOGUE_FILE)


def buy_product(email, product_name, quantity):
    with lock:
        catalogue = load_data(CATALOGUE_FILE)
        clients = load_clients()

        product_found = None
        for product in catalogue:
            if product["name"].lower() == product_name.lower():
                product_found = product
                break

        if product_found is None:
            return False, "Producto no encontrado."

        if product_found["stock"] < quantity:
            return False, "Stock insuficiente."

        product_found["stock"] -= quantity

        for client in clients:
            if client["email"] == email:
                client["operations"].append({
                    "date": now_str(),
                    "type": "Compra",
                    "product": product_found["name"],
                    "quantity": quantity,
                    "price": product_found["price"],
                    "status": "Pagado"
                })
                client["history"].append({
                    "date": now_str(),
                    "description": f"Compra de {product_found['name']} x{quantity}"
                })
                client["last_action"] = f"Compra de {product_found['name']} x{quantity}"
                if email in connected_clients:
                    connected_clients[email]["last_action"] = client["last_action"]
                break

        save_data(CATALOGUE_FILE, catalogue)
        save_clients(clients)
        return True, f"Compra realizada: {product_found['name']} x{quantity}"


def enqueue_client_for_executive(email):
    with lock:
        if email not in waiting_clients:
            waiting_clients.append(email)
            return True
    return False


def get_waiting_clients():
    with lock:
        return waiting_clients.copy()


def connect_next_client(executive_email):
    with lock:
        if executive_email in active_sessions:
            return False, "Este ejecutivo ya está atendiendo a un cliente."

        if not waiting_clients:
            return False, "No hay clientes en espera."

        client_email = waiting_clients.pop(0)
        active_sessions[executive_email] = client_email
        client_to_executive[client_email] = executive_email

        client_conn = connected_clients[client_email]["conn"]
        exec_name = connected_executives[executive_email]["name"]

        if client_email in connected_clients:
            connected_clients[client_email]["last_action"] = "Conversando con ejecutivo"

        clients = load_clients()
        client_name = client_email

        for client in clients:
            if client["email"] == client_email:
                client["last_action"] = "Conversando con ejecutivo"
                client["history"].append({
                    "date": now_str(),
                    "description": f"Derivado a ejecutivo {exec_name}"
                })
                client_name = client["name"]
                break

        save_clients(clients)

    send_message(client_conn, {
        "type": "chat_start",
        "message": f"Te conectaste con el ejecutivo {exec_name}. Escribe normalmente. Para salir escribe /salir."
    })

    return True, f"Ahora atiendes a: {client_name} ({client_email})"


def get_current_client_of_executive(executive_email):
    with lock:
        return active_sessions.get(executive_email)


def disconnect_current_client(executive_email):
    with lock:
        if executive_email not in active_sessions:
            return False, "No hay cliente siendo atendido."

        client_email = active_sessions.pop(executive_email)
        client_to_executive.pop(client_email, None)

        client_conn = connected_clients.get(client_email, {}).get("conn")

        clients = load_clients()
        client_name = client_email

        for client in clients:
            if client["email"] == client_email:
                client["history"].append({
                    "date": now_str(),
                    "description": "Fin de atención con ejecutivo"
                })
                client["last_action"] = "Atención con ejecutivo finalizada"
                client_name = client["name"]
                break

        if client_email in connected_clients:
            connected_clients[client_email]["last_action"] = "Atención con ejecutivo finalizada"

        save_clients(clients)

    if client_conn:
        send_message(client_conn, {
            "type": "chat_end",
            "message": "El ejecutivo finalizó la conversación."
        })

    return True, f"Cliente desconectado de la sesión: {client_name} ({client_email})"


def executive_buy_from_client(executive_email, card_name, price):
    client_email = get_current_client_of_executive(executive_email)
    if not client_email:
        return False, "Primero debes conectarte a un cliente con :connect"

    with lock:
        catalogue = load_data(CATALOGUE_FILE)
        clients = load_clients()

        found = None
        for item in catalogue:
            if item["name"].lower() == card_name.lower():
                found = item
                break

        if found is None:
            found = {
                "name": card_name,
                "price": price,
                "stock": 1
            }
            catalogue.append(found)
        else:
            found["stock"] += 1

        client_name = client_email
        for client in clients:
            if client["email"] == client_email:
                client["operations"].append({
                    "date": now_str(),
                    "type": "Venta a tienda",
                    "product": card_name,
                    "quantity": 1,
                    "price": price,
                    "status": "Comprado por ejecutivo"
                })
                client["history"].append({
                    "date": now_str(),
                    "description": f"Venta negociada de {card_name} por ${price}"
                })
                client["last_action"] = f"Vendió {card_name} a la tienda"
                client_name = client["name"]
                break

        if client_email in connected_clients:
            connected_clients[client_email]["last_action"] = f"Vendió {card_name} a la tienda"

        save_data(CATALOGUE_FILE, catalogue)
        save_clients(clients)

        return True, f"Compra registrada: {card_name} comprado a {client_name} por ${price}"


def publish_card(card_name, price, quantity=1):
    with lock:
        catalogue = load_data(CATALOGUE_FILE)

        found = None
        for item in catalogue:
            if item["name"].lower() == card_name.lower():
                found = item
                break

        if found is None:
            catalogue.append({
                "name": card_name,
                "price": price,
                "stock": quantity
            })
            save_data(CATALOGUE_FILE, catalogue)
            return True, f"Carta {card_name} agregada al catálogo con precio ${price} y stock {quantity}."
        else:
            found["price"] = price
            found["stock"] += quantity
            save_data(CATALOGUE_FILE, catalogue)
            return True, f"Carta {card_name} publicada. Precio ${price}. Stock actual: {found['stock']}."


def get_connected_clients_details():
    with lock:
        details = []
        for email, info in connected_clients.items():
            details.append({
                "email": email,
                "name": info["name"],
                "last_action": info["last_action"]
            })
        return details

def send_chat_from_client(client_email, text):
    with lock:
        executive_email = client_to_executive.get(client_email)

        if not executive_email:
            return False, "Todavía no estás conectado con ningún ejecutivo."

        executive_conn = connected_executives[executive_email]["conn"]
        client_name = connected_clients[client_email]["name"]

    send_message(executive_conn, {
        "type": "chat",
        "from": client_name,
        "message": text
    })

    append_client_history(client_email, f"Mensaje a ejecutivo: {text}")
    update_client_last_action(client_email, "Envió mensaje al ejecutivo")

    return True, "Mensaje enviado."


def send_chat_from_executive(executive_email, text):
    with lock:
        client_email = active_sessions.get(executive_email)

        if not client_email:
            return False, "No estás atendiendo a ningún cliente."

        client_conn = connected_clients[client_email]["conn"]
        exec_name = connected_executives[executive_email]["name"]

    send_message(client_conn, {
        "type": "chat",
        "from": exec_name,
        "message": text
    })

    append_client_history(client_email, f"Mensaje de ejecutivo: {text}")
    update_client_last_action(client_email, "Recibió mensaje del ejecutivo")

    return True, "Mensaje enviado."

def confirm_pending_shipments(email):
    with lock:
        clients = load_clients()

        for client in clients:
            if client["email"] == email:
                confirmed = []

                for operation in client["operations"]:
                    if operation.get("type") == "Compra" and operation.get("status") == "Pagado":
                        operation["status"] = "Envío confirmado"
                        confirmed.append(
                            f"{operation.get('product')} x{operation.get('quantity')}"
                        )

                if not confirmed:
                    return False, "No hay compras pagadas pendientes de confirmar envío."

                client["history"].append({
                    "date": now_str(),
                    "description": "Confirmó envío de: " + ", ".join(confirmed)
                })

                client["last_action"] = "Confirmó envíos pendientes"

                save_clients(clients)

                if email in connected_clients:
                    connected_clients[email]["last_action"] = "Confirmó envíos pendientes"

                return True, "Envíos confirmados: " + ", ".join(confirmed)

        return False, "Cliente no encontrado."

def request_return(email, product_name, quantity):
    with lock:
        clients = load_clients()
        catalogue = load_data(CATALOGUE_FILE)

        for client in clients:
            if client["email"] == email:
                # Buscar una compra válida del producto
                for operation in reversed(client["operations"]):
                    same_product = operation.get("product", "").lower() == product_name.lower()
                    is_purchase = operation.get("type") == "Compra"
                    valid_status = operation.get("status") in [
                        "Pagado",
                        "Envío confirmado"
                        ]

                    if is_purchase and same_product and valid_status:
                        purchased_qty = int(operation.get("quantity", 0))

                        if quantity > purchased_qty:
                            return False, "No puedes devolver más unidades de las compradas."

                        # Actualizar estado de la compra
                        operation["status"] = "Devolución tramitada"

                        # Reingresar stock al catálogo
                        product_found = None
                        for product in catalogue:
                            if product["name"].lower() == product_name.lower():
                                product_found = product
                                break

                        if product_found is None:
                            catalogue.append({
                                "name": product_name,
                                "price": operation.get("price", 0),
                                "stock": quantity
                            })
                        else:
                            product_found["stock"] += quantity

                        # Registrar operación de devolución
                        client["operations"].append({
                            "date": now_str(),
                            "type": "Devolución",
                            "product": product_name,
                            "quantity": quantity,
                            "status": "Devolución tramitada"
                        })

                        client["history"].append({
                            "date": now_str(),
                            "description": f"Solicitó devolución de {product_name} x{quantity}"
                        })

                        client["last_action"] = f"Solicitó devolución de {product_name}"

                        if email in connected_clients:
                            connected_clients[email]["last_action"] = client["last_action"]

                        save_clients(clients)
                        save_data(CATALOGUE_FILE, catalogue)

                        return True, f"Devolución tramitada: {product_name} x{quantity}. Stock actualizado."

                return False, "No se encontró una compra válida de ese producto para devolver."

        return False, "Cliente no encontrado."

def handle_client_role(conn):
    user = None

    while user is None:
        send_message(conn, {"type": "login", "message": "Ingrese email y contraseña"})
        credentials = receive_message(conn)

        if not credentials:
            return

        user = authenticate_client(credentials["email"], credentials["password"])

        if not user:
            send_message(conn, {
                "type": "login_failed",
                "message": "Credenciales inválidas. Intente nuevamente."
            })

    email = user["email"]
    name = user["name"]

    with lock:
        if email in connected_clients:
            send_message(conn, {
                "type": "error",
                "message": "Este cliente ya tiene una sesión activa."
            })
            return

    with lock:
        connected_clients[email] = {
            "name": name,
            "conn": conn,
            "last_action": user.get("last_action", "login")
        }

    print(f"[SERVIDOR] Cliente {name} conectado.")
    log_action(name, "client", "Conexión")
    append_client_history(email, "Inicio de sesión")
    update_client_last_action(email, "Inicio de sesión")

    while True:
        send_message(conn, {
            "type": "menu",
            "message": f"Bienvenido {name}",
            "options": [
                "1. Cambio de contraseña",
                "2. Historial de operaciones",
                "3. Catálogo / Comprar productos",
                "4. Solicitar devolución",
                "5. Confirmar envío",
                "6. Contactarse con un ejecutivo",
                "7. Salir"
            ]
        })

        msg = receive_message(conn)
        if not msg:
            break

        option = msg.get("option")

        if option == "1":
            send_message(conn, {"type": "input", "message": "Ingrese nueva contraseña"})
            new_pass_msg = receive_message(conn)
            if new_pass_msg and "new_password" in new_pass_msg:
                ok = change_password(email, new_pass_msg["new_password"])
                if ok:
                    send_message(conn, {"type": "info", "message": "Contraseña actualizada correctamente."})
                    log_action(name, "client", "Cambio de contraseña")
                else:
                    send_message(conn, {"type": "error", "message": "No se pudo cambiar la contraseña."})

        elif option == "2":
            operations = get_client_operations(email)
            send_message(conn, {"type": "operations", "operations": operations})
            append_client_history(email, "Consulta de historial de operaciones")
            update_client_last_action(email, "Consultó historial")
            log_action(name, "client", "Consulta historial")

        elif option == "3":
            catalogue = get_catalogue()
            send_message(conn, {"type": "catalogue", "catalogue": catalogue})

            append_client_history(email, "Consulta de catálogo")
            update_client_last_action(email, "Consultó catálogo")
            log_action(name, "client", "Consulta catálogo")

            buy_msg = receive_message(conn)
            if buy_msg and buy_msg.get("buy") is True:
                product_name = buy_msg.get("product")
                quantity = int(buy_msg.get("quantity", 1))
                success, text = buy_product(email, product_name, quantity)
                send_message(conn, {"type": "info", "message": text})
                if success:
                    log_action(name, "client", f"Compra: {product_name} x{quantity}")

        elif option == "4":
            send_message(conn, {
                "type": "return_request",
                "message": "Ingrese producto y cantidad a devolver."
            })

            return_msg = receive_message(conn)

            if return_msg:
                product_name = return_msg.get("product", "")
                quantity = int(return_msg.get("quantity", 1))

                ok, text = request_return(email, product_name, quantity)
                send_message(conn, {"type": "info", "message": text})
                log_action(name, "client", f"Solicitar devolución: {product_name} x{quantity}")

        elif option == "5":
            ok, text = confirm_pending_shipments(email)
            send_message(conn, {"type": "info", "message": text})
            log_action(name, "client", "Confirmar envío")

        elif option == "6":
            queued = enqueue_client_for_executive(email)
            append_client_history(email, "Solicitó atención de ejecutivo")
            update_client_last_action(email, "Esperando ejecutivo")

            if queued:
                send_message(conn, {
                    "type": "waiting_executive",
                    "message": "Has sido agregado a la cola de atención. Esperando ejecutivo..."
                    })
            else:
                send_message(conn, {
                    "type": "waiting_executive",
                    "message": "Ya estabas en la cola de atención. Esperando ejecutivo..."
                })
            
            log_action(name, "client", "Solicita ejecutivo")

            while True:
                chat_msg = receive_message(conn)

                if not chat_msg:
                    break

                text = chat_msg.get("message", "")

                if text == "__check__":
                    if email not in client_to_executive and email not in waiting_clients:
                        send_message(conn, {
                            "type": "chat_end",
                            "message": "La conversación con el ejecutivo ha terminado."
                        })
                        break
                    else:
                        send_message(conn, {
                            "type": "info",
                            "message": "Sigues esperando o conectado con un ejecutivo."
                        })
                        continue

                if text == "/salir":
                    exec_conn = None
                    exec_email = None

                    with lock:
                        if email in client_to_executive:
                            exec_email = client_to_executive.pop(email)
                            active_sessions.pop(exec_email, None)

                            if exec_email in connected_executives:
                                exec_conn = connected_executives[exec_email]["conn"]

                        if email in waiting_clients:
                            waiting_clients.remove(email)

                    append_client_history(email, "Cliente salió del chat con ejecutivo")
                    update_client_last_action(email, "Salió del chat con ejecutivo")

                    if exec_conn:
                        send_message(exec_conn, {
                            "type": "info",
                            "message": f"El cliente {name} salió del chat."
                        })

                    send_message(conn, {
                        "type": "chat_end",
                        "message": "Saliste del chat con ejecutivo."
                    })
                    break

                ok, response_text = send_chat_from_client(email, text)

                if not ok:
                    if email not in client_to_executive and email not in waiting_clients:
                        send_message(conn,{
                            "type": "chat_end",
                            "message": "La conversación con el ejecutivo terminó."
                        })
                        break

                    send_message(conn,{
                        "type":"info",
                        "message": response_text
                    })

                    
        elif option == "7":
            send_message(conn, {"type": "info", "message": "Desconectando cliente..."})
            log_action(name, "client", "Desconexión")
            break

        else:
            send_message(conn, {"type": "error", "message": "Opción inválida."})

    with lock:
        connected_clients.pop(email, None)
        if email in waiting_clients:
            waiting_clients.remove(email)

        # si estaba siendo atendido por algún ejecutivo, cerrar esa sesión
        to_remove = []
        for exec_email, client_email in active_sessions.items():
            if client_email == email:
                to_remove.append(exec_email)

        for exec_email in to_remove:
            active_sessions.pop(exec_email, None)

            # aviso al ejecutivo que el cliente se desconectó
            if exec_email in connected_executives:
                send_message(connected_executives[exec_email]["conn"], {
                    "type": "info",
                    "message": f"El cliente {name} se desconectó inesperadamente."
                })

        client_to_executive.pop(email, None)

    print(f"[SERVIDOR] Cliente {name} desconectado.")


def handle_executive_role(conn):
    user = None

    while user is None:
        send_message(conn, {"type": "login", "message": "Ingrese email, contraseña y código 2FA"})
        credentials = receive_message(conn)

        if not credentials:
            return

        user = authenticate_executive(
            credentials["email"],
            credentials["password"],
            credentials["code"]
        )

        if not user:
            send_message(conn, {
                "type": "login_failed",
                "message": "Credenciales o código 2FA inválidos. Intente nuevamente."
            })

    email = user["email"]
    name = user["name"]

    with lock:
        if email in connected_executives:
            send_message(conn, {
                "type": "error",
                "message": "Este ejecutivo ya tiene una sesión activa."
            })
            return

    with lock:
        connected_executives[email] = {
            "name": name,
            "conn": conn
        }
        clients_count = len(connected_clients)

    print(f"[SERVIDOR] Ejecutivo {name} conectado.")
    log_action(name, "executive", "Conexión")

    send_message(conn, {
        "type": "info",
        "message": f"Hola {name}, en este momento hay {clients_count} clientes conectados."
    })

    while True:
        msg = receive_message(conn)
        if not msg:
            break

        command = msg.get("command", "").strip()
        if not command:
            send_message(conn, {"type": "error", "message": "Comando vacío."})
            continue

        parts = command.split()
        cmd = parts[0].lower()

        if cmd == ":status":
            send_message(conn, {
                "type": "status",
                "clients_count": len(connected_clients),
                "waiting_count": len(waiting_clients),
                "waiting_clients": get_waiting_clients()
            })
            log_action(name, "executive", "Comando :status")

        elif cmd == ":details":
            details = get_connected_clients_details()
            send_message(conn, {
                "type": "details",
                "details": details
            })
            log_action(name, "executive", "Comando :details")

        elif cmd == ":connect":
            ok, text = connect_next_client(email)
            send_message(conn, {"type": "info", "message": text})
            log_action(name, "executive", "Comando :connect")

        elif cmd == ":history":
            client_email = get_current_client_of_executive(email)
            if not client_email:
                send_message(conn, {"type": "error", "message": "No estás atendiendo a ningún cliente."})
            else:
                history = get_client_history(client_email)
                send_message(conn, {"type": "history", "history": history, "client_email": client_email})
            log_action(name, "executive", "Comando :history")

        elif cmd == ":operations":
            client_email = get_current_client_of_executive(email)
            if not client_email:
                send_message(conn, {"type": "error", "message": "No estás atendiendo a ningún cliente."})
            else:
                operations = get_client_operations(client_email)
                send_message(conn, {"type": "operations", "operations": operations, "client_email": client_email})
            log_action(name, "executive", "Comando :operations")

        elif cmd == ":catalogue":
            catalogue = get_catalogue()
            send_message(conn, {"type": "catalogue", "catalogue": catalogue})
            log_action(name, "executive", "Comando :catalogue")

        elif cmd == ":buy":
            if len(parts) < 3:
                send_message(conn, {"type": "error", "message": "Uso: :buy [carta] [precio]"})
            else:
                try:
                    price = float(parts[-1])
                    card_name = " ".join(parts[1:-1])
                    ok, text = executive_buy_from_client(email, card_name, price)
                    send_message(conn, {"type": "info", "message": text})
                except ValueError:
                    send_message(conn, {"type": "error", "message": "El precio debe ser numérico."})
            log_action(name, "executive", f"Comando {command}")

        elif cmd == ":publish":
            if len(parts) < 4:
                send_message(conn, {"type": "error", "message": "Uso: :publish [carta] [precio] [cantidad]"})
            else:
                try:
                    quantity = int(parts[-1])
                    price = float(parts[-2])
                    card_name = " ".join(parts[1:-2])

                    if quantity <= 0:
                        send_message(conn, {"type": "error", "message": "La cantidad debe ser mayor que cero."})
                    else:
                        ok, text = publish_card(card_name, price, quantity)
                        send_message(conn, {"type": "info", "message": text})
                except ValueError:
                    send_message(conn, {"type": "error", "message": "El precio y la cantidad deben ser numéricos."})
            log_action(name, "executive", f"Comando {command}")

        elif cmd == ":disconnect":
            ok, text = disconnect_current_client(email)
            send_message(conn, {"type": "info", "message": text})
            log_action(name, "executive", "Comando :disconnect")

        elif cmd == ":exit":
            if email in active_sessions:
                disconnect_current_client(email)
            send_message(conn, {"type": "info", "message": "Desconectando ejecutivo..."})
            log_action(name, "executive", "Desconexión")
            break

        else:
            if command.startswith(":"):
                send_message(conn, {"type": "error", "message": "Comando no implementado."})
            else:
                ok, text = send_chat_from_executive(email, command)
                if not ok:
                    send_message(conn, {"type": "error", "message": text})

    with lock:
        connected_executives.pop(email, None)
        active_sessions.pop(email, None)

    print(f"[SERVIDOR] Ejecutivo {name} desconectado.")


def handle_connection(conn, addr):
    try:
        send_message(conn, {"type": "info", "message": "Indique rol: client o executive"})
        msg = receive_message(conn)

        if not msg:
            conn.close()
            return

        role = msg.get("role")

        if role == "client":
            handle_client_role(conn)
        elif role == "executive":
            handle_executive_role(conn)
        else:
            send_message(conn, {"type": "error", "message": "Rol inválido."})

    except Exception as e:
        print(f"[ERROR] {addr}: {e}")
    finally:
        conn.close()


def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((HOST, PORT))
    server.listen()
    print(f"[SERVIDOR] Escuchando en {HOST}:{PORT}")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=handle_connection, args=(conn, addr), daemon=True)
        thread.start()


if __name__ == "__main__":
    start_server()