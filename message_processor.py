import boto3
import urllib.parse
from botocore.exceptions import ClientError
import email
from email import policy
import re


def process_s3_event(event):
    """
    Procesa el evento de S3 cuando se sube un nuevo archivo al bucket.
    Devuelve un diccionario con el remitente del correo y el contenido del archivo.
    """
    s3 = boto3.client("s3")

    bucket_name = event['Records'][0]['s3']['bucket']['name']
    object_key = urllib.parse.unquote_plus(event['Records'][0]['s3']['object']['key'], encoding='utf-8')

    try:
        response = s3.get_object(Bucket=bucket_name, Key=object_key)
        email_content = response['Body'].read()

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
    Extrae el destinatario y el contenido de texto plano de un email crudo (bytes),
    tal como llega guardado por SES en S3.
    """
    try:
        msg = email.message_from_bytes(email_content, policy=policy.default)
        to_address = msg['to']

        if msg.is_multipart():
            for part in msg.iter_parts():
                if part.get_content_type() == "text/plain":
                    message_content = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8')
                    break
        else:
            message_content = msg.get_payload(decode=True).decode(msg.get_content_charset() or 'utf-8')

        return {
            'to_address': extract_uuid(to_address),
            'message': message_content
        }

    except Exception as e:
        print(f"Error al parsear el contenido del correo: {str(e)}")
        raise Exception(f"Error al parsear el contenido del correo: {str(e)}")


def extract_uuid(to_address):
    """Extrae el UUID del destinatario, p.ej. de 'a1b2c3d4-...-90ab@tudominio.com'."""
    uuid_regex = r'[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}'
    match = re.search(uuid_regex, to_address)
    return match.group(0) if match else None
