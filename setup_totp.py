import pyotp
import qrcode

secret = pyotp.random_base32()
email = "3alejandro.basterrica@gmail.com"
issuer = "ProyectoSockets"

totp = pyotp.TOTP(secret)
uri = totp.provisioning_uri(name=email, issuer_name=issuer)

print("SECRETO TOTP:", secret)
print("URI:", uri)

img = qrcode.make(uri)
img.save("totp_qr.png")

print("Se generó el archivo totp_qr.png")