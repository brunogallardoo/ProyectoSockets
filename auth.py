import pyotp
from database import load_data

CLIENTS_FILE = "data/clients.json"
EXECUTIVES_FILE = "data/executives.json"


def authenticate_client(email, password):
    clients = load_data(CLIENTS_FILE)
    for client in clients:
        if client["email"] == email and client["password"] == password:
            return client
    return None


def authenticate_executive(email, password, code):
    executives = load_data(EXECUTIVES_FILE)
    for executive in executives:
        if executive["email"] == email and executive["password"] == password:
            secret = executive["totp_secret"]
            if not secret:
                return None
            totp = pyotp.TOTP(secret)
            if totp.verify(code):
                return executive
    return None