from dynamodb_service import save_transaction_to_dynamodb
from transaction_model import Transaction
from cognito_service import get_user_sub_by_attribute
import requests
import boto3
import json
import boto3
import urllib.parse
from botocore.exceptions import ClientError
import email
from email import policy
import re

def process_whatsapp_message(body):
    """
    Procesa el cuerpo del mensaje de WhatsApp y extrae el número de teléfono, tipo de mensaje y el contenido.
    Maneja tanto mensajes de texto como imágenes.
    """
    try:
        entry = body['entry'][0]

        # Accede al valor de 'changes'
        change_value = entry['changes'][0]['value']

        # Extrae el número de teléfono 'from'
        phone = '+' + str(change_value["messages"][0]["from"])

        # Si también necesitas el 'phone_number_id' desde 'metadata'
        phone_id = change_value["metadata"]["phone_number_id"]

        # Navegamos en el contenido del evento de WhatsApp
        for entry in body.get('entry', []):
            for change in entry.get('changes', []):
                if change.get('field') == 'messages':
                    messaging_product = change['value'].get('messaging_product', '')
                    if messaging_product == 'whatsapp':
                        # Obtenemos los mensajes
                        messages = change['value'].get('messages', [])
                        for message in messages:
                            # Extraemos el número de teléfono del remitente
                            sender_id = message.get('from')
                            
                            # Verificamos si el mensaje es de texto
                            if 'text' in message:
                                text_body = message.get('text', {}).get('body', '')
                                if sender_id and text_body:
                                    return {
                                        'from': sender_id,
                                        'message': text_body,
                                        'type': 'text',
                                        'phone': phone,
                                        'phone_number': phone,
                                        'phone_id': phone_id
                                    }

                            # Verificamos si el mensaje es una imagen
                            elif 'image' in message:
                                image_id = message.get('image', {}).get('id', '')
                                mime_type = message.get('image', {}).get('mime_type', '')
                                sha256_hash = message.get('image', {}).get('sha256', '')
                                
                                if sender_id and image_id:
                                    return {
                                        'from': sender_id,
                                        'image_id': image_id,
                                        'mime_type': mime_type,
                                        'sha256': sha256_hash,
                                        'type': 'image'
                                    }
    except Exception as e:
        print(f"Error processing WhatsApp message: {str(e)}")
        return None

    return None

def process_text_message(message):
    """
    Procesa el mensaje de texto recibido, extrae los detalles de la transacción
    y guarda la información en DynamoDB.
    """
    sender_id = message['from']  # Número de teléfono
    text = message['text']['body']
    print(f"Received message from {sender_id}: {text}")

    # Obtener el 'sub' (ID único del usuario) desde Cognito
    try:
        user_sub = get_user_sub_by_attribute(sender_id)
        print(f"User sub found for {sender_id}: {user_sub}")
    except Exception as e:
        print(f"Error fetching user sub for {sender_id}: {str(e)}")
        raise Exception(f"Error fetching user sub for {sender_id}: {str(e)}")

    # Extraer datos del mensaje de texto
    transaction_name, amount, category = extract_transaction_details(text)

    # Crear el modelo de la transacción
    transaction = Transaction(
        transaction_name=transaction_name,
        amount=amount,
        category=category,
        owner=user_sub,  # Asignar el 'sub' como el owner de la transacción
    )

    # Guardar la transacción en DynamoDB
    save_transaction_to_dynamodb(transaction)

    return f"Transaction from {sender_id} processed successfully"

def extract_transaction_details(text):
    """
    Extrae los detalles de la transacción desde el mensaje de texto.
    Adaptar esta función según el formato del mensaje que esperas recibir.
    """
    try:
        # Ejemplo: si el mensaje es "Compra 100 Comida"
        parts = text.split(" ")
        if len(parts) < 3:
            raise ValueError("Formato incorrecto del mensaje")

        transaction_name = parts[0]
        amount = float(parts[1])
        category = parts[2]

        return transaction_name, amount, category

    except (ValueError, IndexError) as e:
        print(f"Error parsing transaction details: {str(e)}")
        raise ValueError("Error en el formato del mensaje, asegúrate de enviar: Nombre Monto Categoría")


def download_image(image_id,access_token):
    print(image_id)
    print(access_token)
    url = 'https://graph.facebook.com/v17.0/'+image_id
    headers = {'Authorization':  access_token}
    print("Requesting")
    response = requests.get(url, headers=headers)
    print(response)
    responsejson = response.json()
    if('url' in responsejson):
        print("Responses: "+ str(responsejson))
        return responsejson['url']
    else:
        print("No URL returned")
        return None


def process_s3_event(event):
    """
    Procesa el evento de S3 cuando se sube un nuevo archivo al bucket.
    Devuelve un diccionario con el remitente del correo y el contenido del archivo.
    """
    s3 = boto3.client("s3",region_name='us-east-1')

    # Obtener el nombre del bucket y la clave del objeto
    bucket_name = event['Records'][0]['s3']['bucket']['name']
    object_key = urllib.parse.unquote_plus(event['Records'][0]['s3']['object']['key'], encoding='utf-8')

    try:
        # Descargar el objeto de S3
        response = s3.get_object(Bucket=bucket_name, Key=object_key)
        email_content = response['Body'].read()

        # Procesar el contenido del correo
        email_info = extract_email_info(email_content)

        return {
            'from': email_info['to_address'],
            'message': email_info['message']
        }
    
    except ClientError as e:
        print(f"Error al obtener el objeto de S3: {str(e)}")
        raise Exception(f"Error al obtener el objeto de S3: {str(e)}")
    
    except Exception as e:
        print(f"Error procesando el evento de S3: {str(e)}")
        raise Exception(f"Error procesando el evento de S3: {str(e)}")

def extract_email_info(email_content):
    """
    Función que extrae el remitente y el contenido del correo a partir de los bytes del archivo.
    Utiliza la librería 'email' para parsear correctamente el correo electrónico.
    """
    try:
        # Parsear el contenido del correo utilizando BytesParser con la política por defecto
        msg = email.message_from_bytes(email_content, policy=policy.default)

        # Obtener el remitente del correo ('From')
        to_address = msg['to']
        

        # Obtener el contenido del mensaje (puede ser texto plano o HTML)
        if msg.is_multipart():
            # Si el mensaje es multipart, iteramos para encontrar el contenido de texto
            for part in msg.iter_parts():
                if part.get_content_type() == "text/plain":
                    message_content = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8')
                    break
        else:
            # Si no es multipart, extraemos el contenido directamente
            message_content = msg.get_payload(decode=True).decode(msg.get_content_charset() or 'utf-8')

        return {
            'to_address': extract_uuid(to_address),
            'message': message_content
        }
    
    except Exception as e:
        print(f"Error al parsear el contenido del correo: {str(e)}")
        raise Exception(f"Error al parsear el contenido del correo: {str(e)}")

def extract_uuid(to_address):
    # Expresión regular para detectar un UUID en el formato estándar de 8-4-4-4-12
    uuid_regex = r'[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}'
    
    # Buscar el UUID en la dirección de correo
    match = re.search(uuid_regex, to_address)
    
    if match:
        return match.group(0)  # Retornar el UUID si se encuentra
    else:
        return None  # Si no se encuentra UUID, retornar None