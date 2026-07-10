import json
import os
from message_processor import process_s3_event
from dynamodb_service import save_transaction_to_dynamodb
from dotenv import load_dotenv
from transaction_model import Transaction
from botocore.exceptions import ClientError
import logging as logger
from pydantic_ai import Agent
from pydantic_ai.models.bedrock import BedrockConverseModel
from pydantic_ai.providers.bedrock import BedrockProvider
from models import TransactionModel
load_dotenv()

logger.basicConfig(level=logger.INFO)


def lambda_handler(event, context):
    """
    Punto de entrada del Lambda: se dispara con el evento S3 `ObjectCreated`
    que SES genera al guardar el email reenviado, extrae la transacción con
    un modelo de Amazon Bedrock, y la guarda en DynamoDB.
    """
    logger.info("Event: %s", json.dumps(event))

    try:
        message_text = process_s3_event(event)
        message_text["created_by"] = "email"
        logger.info("MESSAGE_TEXT: %s", message_text)

        owner = resolve_owner(message_text["from"])
        logger.info("OWNER: %s", owner)

        return process_transaction(message_text, owner)

    except ClientError as e:
        print(f"Error in AWS service call: {str(e)}")
        return error_response(f"Error in AWS service call: {str(e)}")
    except Exception as e:
        print(f"Error processing event: {str(e)}")
        return error_response(f"Error processing the event: {str(e)}")


def resolve_owner(recipient_uuid):
    """
    Resuelve el owner de la transacción.

    El UUID extraído de la dirección de correo (`{uuid}@tudominio.com`) ya es,
    por diseño, el identificador de la cuenta — así que por defecto se usa tal
    cual, sin dependencias externas. Si defines USER_POOL_ID, se valida además
    contra un User Pool de Cognito (útil para una app multiusuario).
    """
    if os.getenv("USER_POOL_ID"):
        from cognito_service import get_user_sub_by_attribute
        return get_user_sub_by_attribute("sub", recipient_uuid)
    return recipient_uuid


def process_transaction(message_text, owner):
    """Extrae los datos de la transacción y la guarda en DynamoDB."""
    response_json = get_transaction_data(message_text["message"])
    transaction_data = json.loads(response_json)
    logger.info("TRANSACTION_DATA: %s", transaction_data)
    transaction_data["owner"] = owner
    transaction_data["created_by"] = message_text["created_by"]

    save_transaction_to_dynamodb(Transaction(**transaction_data))

    return {
        'statusCode': 200,
        'body': json.dumps('Transaction processed successfully')
    }


def error_response(message):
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


if __name__ == "__main__":
    event_s3 = {
        "Records": [
            {
                "eventVersion": "2.1",
                "eventSource": "aws:s3",
                "awsRegion": "us-east-1",
                "eventTime": "2026-01-29T14:25:56.076Z",
                "eventName": "ObjectCreated:Put",
                "s3": {
                    "s3SchemaVersion": "1.0",
                    "bucket": {
                        "name": "your-bucket-name",
                        "arn": "arn:aws:s3:::your-bucket-name"
                    },
                    "object": {
                        "key": "emails/example-object-key",
                        "size": 7924
                    }
                }
            }
        ]
    }
    print(lambda_handler(event_s3, ""))
