import json


def send_message(sock, data):
    message = json.dumps(data) + "\n"
    sock.sendall(message.encode("utf-8"))


def receive_message(sock):
    buffer = ""
    while "\n" not in buffer:
        chunk = sock.recv(4096).decode("utf-8")
        if not chunk:
            return None
        buffer += chunk

    line, _ = buffer.split("\n", 1)
    return json.loads(line)