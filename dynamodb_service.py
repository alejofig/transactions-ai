import boto3
import uuid
from datetime import datetime
from dotenv import load_dotenv
import os
from boto3.dynamodb.conditions import Attr
import logging as logger
from decimal import Decimal

logger.basicConfig(level=logger.INFO)

dynamodb = boto3.resource('dynamodb')
load_dotenv()
DYNAMO_TABLE_NAME = os.getenv("DYNAMO_TABLE_NAME")

def save_transaction_to_dynamodb(transaction):
    """
    Guarda una transacción en la tabla DynamoDB.
    """
    table = dynamodb.Table(DYNAMO_TABLE_NAME)
    try:
        # Crear la fecha actual en formato AWSDate
        current_date = datetime.utcnow().strftime('%Y-%m-%d')
        Item={
            'id': transaction.id,
            'transactionName': transaction.transaction_name,
            'amount': Decimal(transaction.amount),
            'category': transaction.category,
            'date': current_date,
            'transactionType':"Expense",
            'notes': transaction.notes,
            'receiptImageUrl': transaction.receipt_image_url,
            'receiptImageKey': transaction.receipt_image_key,
            'owner': transaction.owner,
            "updatedAt":transaction.updated_at,
            "createdAt": transaction.created_at,
            "createdBy": transaction.created_by,
            "__typename": "Transaction"

        }
        # Guardar la transacción en DynamoDB
        print(Item)
        table.put_item(Item=Item)
        print(f"Transacción guardada exitosamente en DynamoDB para {transaction.owner}")

    except Exception as e:
        print(f"Error al guardar en DynamoDB: {str(e)}")
        raise Exception("Error guardando la transacción en DynamoDB")


def delete_transactions_by_name(transaction_name_substring):
    """
    Elimina transacciones que contengan un substring en transactionName.
    """
    table = dynamodb.Table(DYNAMO_TABLE_NAME)

    try:
        # Escanear la tabla para encontrar las transacciones que coincidan
        response = table.scan(
            FilterExpression=Attr('transactionName').contains(transaction_name_substring)
        )
        items = response.get('Items', [])

        # Eliminar cada transacción que coincida
        for item in items:
            table.delete_item(
                Key={
                    'id': item['id']
                }
            )
            print(f"Transacción con id {item['id']} eliminada exitosamente.")

    except Exception as e:
        print(f"Error al eliminar transacciones en DynamoDB: {str(e)}")
        raise Exception("Error eliminando las transacciones en DynamoDB")
    
