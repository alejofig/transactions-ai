import json
import boto3
import os
from message_processor import process_whatsapp_message, download_image, process_s3_event
from dynamodb_service import save_transaction_to_dynamodb
from utils import build_response, validate_healthcheck, whatsapp_response
from dotenv import load_dotenv
from cognito_service import get_user_sub_by_attribute
from transaction_model import Transaction
from botocore.exceptions import ClientError
import logging as logger
from pydantic_ai import Agent
from pydantic_ai.models.bedrock import BedrockConverseModel
from pydantic_ai.providers.bedrock import BedrockProvider
from models import TransactionModel
load_dotenv()

# Inicializa el cliente S3
s3 = boto3.client('s3')
logger.basicConfig(level=logger.INFO)
# Constantes
WHATS_VERIFICATION_TOKEN = os.getenv('WHATS_VERIFICATION_TOKEN')
HTTP_METHOD_GET = "GET"
HTTP_METHOD_POST = "POST"
S3_EVENT_SOURCE = "aws:s3"

def lambda_handler(event, context):
    """
    Punto de entrada principal para Lambda. Procesa el evento de WhatsApp o S3,
    genera un JSON utilizando AWS Bedrock y guarda los datos en DynamoDB.
    """


    logger.info("Event: %s", json.dumps(event))

    try:
        # Detectar si es una solicitud HTTP GET o POST
        if is_http_request(event):
            return handle_http_event(event)

        # Detectar si es un evento de S3
        if is_s3_event(event):
            return handle_s3_event(event)

        return error_response("Unhandled event type")

    except ClientError as e:
        print(f"Error in AWS service call: {str(e)}")
        return error_response(f"Error in AWS service call: {str(e)}")
    except Exception as e:
        print(f"Error processing event: {str(e)}")
        return error_response(f"Error processing the event: {str(e)}")


def is_http_request(event):
    """Verifica si el evento es una solicitud HTTP GET o POST."""
    return "requestContext" in event and "http" in event["requestContext"]

def handle_http_event(event):
    """Procesa un evento HTTP (GET o POST)."""
    method = event["requestContext"]["http"]['method']

    if method == HTTP_METHOD_GET:
        return build_response(200, validate_healthcheck(event, os.getenv('WHATS_VERIFICATION_TOKEN')))

    elif method == HTTP_METHOD_POST:
        body = json.loads(event['body'])
        message_text = process_whatsapp_message(body)
        print(message_text)
        if "image" in message_text["type"]:
            print(download_image(message_text["image_id"], WHATS_VERIFICATION_TOKEN))
        message_text["created_by"] = "whatsapp"
        user = get_user_sub_by_attribute("phone_number", "+" + message_text["from"])
        print("USUARIO: ",user)
        return process_transaction(message_text, user)

def is_s3_event(event):
    """Verifica si el evento es de tipo S3."""
    return 'Records' in event and event['Records'][0]['eventSource'] == S3_EVENT_SOURCE

def handle_s3_event(event):
    """Procesa un evento de S3."""
    message_text = process_s3_event(event)
    message_text["created_by"] = "email"
    logger.info("MESSAGE_TEXT: %s", message_text)
    user = get_user_sub_by_attribute("sub", message_text["from"])
    logger.info("USUARIO: %s", user)
    return process_transaction(message_text, user)

def process_transaction(message_text, user):
    """Procesa la transacción a partir del mensaje y el usuario."""
    response_json = get_transaction_data(message_text['message'])
    transaction_data = json.loads(response_json)
    logger.info("TRANSACTION_DATA: %s", transaction_data)
    transaction_data["owner"] = f"{user}::{user}"
    transaction_data["created_by"] = message_text["created_by"]
    # Guardar la transacción en DynamoDB
    save_transaction_to_dynamodb(Transaction(**transaction_data))
    #phone, whats_token, phone_id, message, in_reply_to)
    #whatsapp_response(message_text["from"], WHATS_VERIFICATION_TOKEN,message_text["phone_id"], "Estamos procesando tu transacción")
    return {
        'statusCode': 200,
        'body': json.dumps('Transaction processed successfully')
    }

def error_response(message):
    """Genera una respuesta de error."""
    return {
        'statusCode': 500,
        'body': json.dumps(message)
    }

def get_transaction_data(message):
    """Extrae los datos estructurados de la transacción usando un modelo de Amazon Bedrock."""
    model = BedrockConverseModel(
        os.getenv('BEDROCK_MODEL_ID', 'us.amazon.nova-lite-v1:0'),
        provider=BedrockProvider(region_name=os.getenv('AWS_REGION', 'us-east-1')),
    )
    agent = Agent(model, output_type=TransactionModel)
    result = agent.run_sync(message)
    return result.output.model_dump_json()

# event_http ={
#     "version": "2.0",
#     "routeKey": "POST /",
#     "rawPath": "/",
#     "rawQueryString": "",
#     "headers": {
#         "accept": "*/*",
#         "accept-encoding": "deflate, gzip",
#         "content-length": "513",
#         "content-type": "application/json",
#         "host": "5tlodc0mzj.execute-api.us-east-1.amazonaws.com",
#         "user-agent": "facebookexternalua",
#         "x-amzn-trace-id": "Root=1-670da702-1bb18d4d47e1a363367030e5",
#         "x-forwarded-for": "69.171.251.5",
#         "x-forwarded-port": "443",
#         "x-forwarded-proto": "https",
#         "x-hub-signature": "sha1=5316a3760da12fc5cb6c67c84aa7016e6ec0de54",
#         "x-hub-signature-256": "sha256=e92001020e24d0a7599c13f4a6fbd5bec02d82ef7c8b6fde0b5b73cd36a3aaf4"
#     },
#     "requestContext": {
#         "accountId": "344488016360",
#         "apiId": "5tlodc0mzj",
#         "domainName": "5tlodc0mzj.execute-api.us-east-1.amazonaws.com",
#         "domainPrefix": "5tlodc0mzj",
#         "http": {
#             "method": "POST",
#             "path": "/",
#             "protocol": "HTTP/1.1",
#             "sourceIp": "69.171.251.5",
#             "userAgent": "facebookexternalua"
#         },
#         "requestId": "fqcIgiqSIAMEPDA=",
#         "routeKey": "POST /",
#         "stage": "$default",
#         "time": "14/Oct/2024:23:19:30 +0000",
#         "timeEpoch": 1728947970949
#     },
#     "body": "{\"object\":\"whatsapp_business_account\",\"entry\":[{\"id\":\"469692609551886\",\"changes\":[{\"value\":{\"messaging_product\":\"whatsapp\",\"metadata\":{\"display_phone_number\":\"15551428655\",\"phone_number_id\":\"496964136823609\"},\"contacts\":[{\"profile\":{\"name\":\"Alejandro Figueroa\"},\"wa_id\":\"573102067882\"}],\"messages\":[{\"from\":\"573102067882\",\"id\":\"wamid.HBgMNTczMTAyMDY3ODgyFQIAEhggMEI4NkE2RDIzMEZFQkVCMEFCMTIzNzI1MjM1ODhBQzAA\",\"timestamp\":\"1728947969\",\"text\":{\"body\":\"Compra en makro 30000\"},\"type\":\"text\"}]},\"field\":\"messages\"}]}]}",
#     "isBase64Encoded": False
# }

# print(lambda_handler(event_http,""))




if __name__ == "__main__":
    event_s3 = {
    "Records": [
        {
            "eventVersion": "2.1",
            "eventSource": "aws:s3",
            "awsRegion": "us-east-1",
            "eventTime": "2024-10-17T14:25:56.076Z",
            "eventName": "ObjectCreated:Put",
            "userIdentity": {
                "principalId": "AWS:AROA5LARBMCTURRBXHO5N:a41222c1c2b64d0ebdbdcb1726831276"
            },
            "requestParameters": {
                "sourceIPAddress": "35.165.18.59"
            },
            "responseElements": {
                "x-amz-request-id": "330S1CDK83PAJ790",
                "x-amz-id-2": "4qSL78bf5A6kmERizZ69BHkJurBWH2PSh0DoMh5WHOTQveyiUkZYG+aXC0WEeVM+hKrEB2RoEW+z20FEPwCHLGcTEITJfnZW"
            },
            "s3": {
                "s3SchemaVersion": "1.0",
                "configurationId": "fa486c07-efad-4ce4-8778-a4fb8e5514a6",
                "bucket": {
                    "name": "tx-pengu-ia",
                    "ownerIdentity": {
                        "principalId": "A1BIRSTVL6DKDC"
                    },
                    "arn": "arn:aws:s3:::tx-pengu-ia"
                },
                "object": {
                    "key": "emails/48bpk7k04ljo8m3se6r7g9t9aaphmk1ro9nfrgo1",
                    "size": 7924,
                    "eTag": "029da502654480062ae99e3a43028ec6",
                    "sequencer": "0067111E73EDD7AF23"
                }
            }
        }
    ]
}
    print(lambda_handler(event_s3,""))