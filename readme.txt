PROYECTO N°1 Sockets

Para hacer uso del código, se dene hacer lo siguiente:
1. Abir en VSCode "File" -> "Open Folder" -> "[Nombre Carpeta]" (En el caso de mi computador, está guardado como "ProyectoSockets", pero si lo cambian debiera de funcionar igual)

2. Una vez abierto, se abrirán en el "EXPLORER" de la izquierda de VSCode los archivos correspondientes, que vienen siendo "__pycache__" (creado automáticamente así que es irrelevante), "data", que es la carpeta donde se guardan los archivos .json (los cuales se explicarán a futuro que hace cada uno), "venv", que es el entorno virtual donde se trabajó el proyecto, y los archivos .py, .png y los txt.

3. De los archivos .json, "catalogue.json" es el catálogo de productos que se trabajan en la simulación, "clients.json" es la fuente de los clientes que se utilizan, y lo mismo para "executives.json", donde se encuentran los datos de los ejecutivos. Finalmente, "logs.json" es el archivo donde se guardan todos los registros de funcionamiento del programa.

4. Respecto a los archivos .txt, existen dos, el primero es el "requirements.txt", que tal como dice su nombre es para dejar en un lugar específico que librerías externas se utilizaron en el proyecto, y como activar el venv al abir un terminal en caso de que no se abra de manera automática. El segundo archivo, el presente "readme.txt", tal como ven es una explicación general de uso del proyecto y una explicación general de todo.

5. El archivo .png, es único y cambia de manera automática al hacer correr el archivo "setup_totp.py", el cual se escanea dentro de "Google Authenticator" para registrar el código necesario para acceder como ejecutivo mediante el 2FA.

6. Respecto a los archivos .py, se tiene lo siguiente:
    6.1. "server.py", es el archivp principal del sistema, con su función principal levantar el servidor TCP en 127.0.0.1:5000, en donde acepta las conexiones entrantes y crea un thread independiente para cada usuario.
        Existen varias estructuras globales internas, como:
            connected_clients     ->  clientes conectados
            connected_executives  ->  ejecutivos conectados
            waiting_clients       ->  cola de clientes esperando ejecutivo
            active_sessions       ->  relación ejecutivo → cliente
            client_to_executive   ->  relación cliente → ejecutivo 
        En donde además una un "lock" para proteger las secciones críticas que en el desarrollo crearon problemas o importantes a la hora del funcionamiento principal, como por ejemplo el catálogo, donde se asegura que los requisitos de la pauta se cumplan.

        El flujo general del código es:
            Crear socket
            ↓
            Bind a 127.0.0.1:5000
            ↓
            Listen
            ↓
            Aceptar conexión
            ↓
            Crear thread
            ↓
            Recibir rol: cliente o ejecutivo
            ↓
            Autenticar usuario
            ↓
            Procesar mensajes según el rol
        En donde para clientes y ejecutivos cumplen con las funciones solicitadas en el enunciado del proyecto.
        En conjunto a lo anterior, registra todas las acciones en "logs.json"
    
    6.2. "client.py", es el archivo que represental la terminal que utiliza el cliente, la cual se conecta al servidor mediante un socket TCP y permite que el usuario interactúe correctamente con el menú.
        El flujo es:
            Conectarse al servidor
            ↓
            Enviar rol client
            ↓
            Ingresar correo y contraseña
            ↓
            Recibir menú
            ↓
            Enviar opción seleccionada
            ↓
            Mostrar respuesta del servidor
        
        En donde el cliente puede:
            1. Cambiar contraseña
            2. Ver historial de operaciones
            3. Ver catálogo y comprar
            4. Solicitar devolución
            5. Confirmar envío
            6. Contactarse con ejecutivo
            7. Salir

        Cabe destacar que se utiliza un hilo receptor (reciever_loop) y una cola (incoming_loop), que permite recibir mensajes del servidor sin bloquear la interacción en su totalidad, lo que permite que el chat con el ejecutivo sea más cercano a un funcionamiento de chat de mensajería estándar, donde se puede mandar más de un mensaje a la vez antes de que respondan, y no espera a que el ejecutivo hable para seguir escirbiendo.
        También valida las entradas básicas, como las respuestas del "s/n" y cantidades positivas en compras.

    6.3 "executive.py", representa el terminal ejecutivo, donde se conecta al servidor y solicita correo, contraseña y el código 2FA, lo que después permite ejecutar los comandos definidos.
        El flujo es:
            Conectarse al servidor
            ↓
            Enviar rol executive
            ↓
            Ingresar correo, contraseña y código 2FA
            ↓
            Recibir bienvenida
            ↓
            Ingresar comandos
            ↓
            Servidor procesa y responde
        
        Donde sus comandos son:
            :status      -> muestra clientes conectados y cola de espera
            :details     -> muestra clientes conectados y última acción
            :connect     -> toma al siguiente cliente en cola
            :history     -> muestra historial del cliente atendido
            :operations  -> muestra operaciones del cliente atendido
            :catalogue   -> muestra catálogo
            :buy         -> compra una carta al cliente
            :publish     -> publica una carta con precio y cantidad
            :disconnect  -> termina la atención con el cliente
            :exit        -> desconecta al ejecutivo
        
        Como dato extra, este también usa la lógica de un hilo receptor para tener un chat con el cliente de manera más fluida.
    
    6.4. "auth.py", archivo que contiene las funciones de autenticación, con dos funciones principales:
            authenticate_client(email, password)
            authenticate_executive(email, password, code)
        La primera, "authenticate_client(email, password)", revisa si el correo y la contraseña existen en "clients.json"
        La segunda, "authenticate_executive(email, password, code)", además de validar correo y contraseña en "executives.json", valida un código TOTP usando "pyotp". Código el  cual corresponde al 2FA configurado previamente con Google Authenticator.
    
    6.5. "database.py", archivo que centraliza la lectura y la escritura de los archivos .json utilizados en el proyecto. El cual tiene dos funciones:
            load_data(path)
            save_data(path, data)
        El cual su objetivo es evitar repetir código cada vez que se necesite cargar o guardar información.
        Tal como se mencionó, se usa para manejar los archivos:
            clients.json
            executives.json
            catalogue.json
            logs.json
    
    6.6. "protocol.py", archivo que define como se envían y reciben mensajes entre cliente, ejecutivo y servidor. Estos mensajes se envían en formato JSON y terminan con \n. Sus funciones principales son:
            send_message(sock, data)
            receive_message(sock)
        En donde "send_message(sock, data)" convierte un diccionario de Python a JSON y lo envía por socket.
        Y "receive_message(sock)" espera hasta recibir el mensaje completo, lo decodifica y posteriormente lo transforma nuevamente en diccionario.

        Por estas razones, el sistema no llega a enviar texto suelto, sino de manera estructurada, como por ejemplo:
            {
            "type": "chat",
            "from": "Cliente 1",
            "message": "Hola"
            }
    
    6.7. "setup_totp.py", se utiliza para configurar el sistema 2FA de los ejecutivos, el cual genera:
            - un secreto TOTP
            - una URI de autenticación
            - un código QR
        Donde el QR se puede escanear con Google Authenticator para crear los códigos temporales.
        Su flujo general es:
            Generar secret con pyotp
            ↓
            Crear URI TOTP
            ↓
            Generar imagen QR con qrcode
            ↓
            Guardar totp_qr.png
        Donde el secret creado con pyotp debe copiarse dentro de "executives.json" en el campo: "totp_secret": "--"
    
    6.8. "run_demo.py", este archivo solamente se utiliza para ejecutarlo y abrir directamente todos los archvios de interés, pero como tal no hace nada más relevante, solamente es para ahorrar tiempo. Y de todas maneras hay veces que es más limpio mostrando su funcionamiento en el mismo terminal de VS Code, ya que este abre todo por separado.

7. Una vez explicado todo, se puede pasar a la explicación general, donde los pasos son:
    7.1. Librerías necesarias:
            pyotp
            qrcode
            pillow

    7.2. Preparación del entorno:
        a. Crear entorno virtual:
        python -m venv venv

        b. Activar entorno virtual

        En Windows:
        venv\Scripts\activate

        En Linux/Mac:
        source venv/bin/activate

        c. Instalar librerías

        d. Generar secret TOTP y QR:
        python setup_totp.py (en terminal)

        e. Copiar el secret generado en data/executives.json

        f. Escanear el archivo totp_qr.png con Google Authenticator
        IMPORTANTE: para cada nuevo ejecutivo que se crea, no se crea un archivo .png adicional, sino que se reemplaza el ya existente, por lo que una vez definido el primer ejecutivo, se debe de ir a cambiar el nombre en el archivo "setup_totp.py", en el bloque:
            secret = pyotp.random_base32()
            email = "alejandro.basterrica@gmail.com" -> Este se reemplaza
            issuer = "ProyectoSockets"
    cosa que en la aplicación de google authenticator salga con un nombre distinto al ya creado, y se debe rehacer el proceso de copiar el código solo que ahora en el nuevo ejecutivo.

    7.3. Ejecutar el proyecto:
        Se deben abrir como mínimo tres terminales, en donde se deben ejecutar:
            python server.py
            python client.py
            python executive.py
    
    7.4. Hacer las pruebas necesarias, en caso personal, para mantenerlo ordenado abri una terminal con "server.py", y luego cuando abrí la segunda, en vez de abrir otra con "New Terminal", utilicé "Split Terminal", cosa de tener los siete clientes necesarios al mismo tiempo, lo cual repetí para los tres ejecutivos.