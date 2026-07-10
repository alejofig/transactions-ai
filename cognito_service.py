import boto3
from botocore.exceptions import ClientError
import os
from dotenv import load_dotenv

load_dotenv()

# Inicializa el cliente de Cognito
cognito_client = boto3.client('cognito-idp')

# Reemplaza con tu User Pool ID
USER_POOL_ID = os.getenv("USER_POOL_ID")

def get_user_sub_by_attribute(attribute_name, attribute_value):
    """
    Busca un usuario en Cognito por un atributo dado (por ejemplo, teléfono o correo electrónico)
    y devuelve su sub (ID único).
    """
    try:
        # Buscar el usuario en el User Pool de Cognito utilizando el atributo dinámico
        response = cognito_client.list_users(
            UserPoolId=USER_POOL_ID,
            Filter=f'{attribute_name} = "{attribute_value}"'
        )
        
        if response['Users']:
            # Asumimos que el primer usuario encontrado es el correcto
            user = response['Users'][0]
            
            # Buscar el atributo 'sub' en los atributos del usuario
            sub = None
            for attribute in user['Attributes']:
                if attribute['Name'] == 'sub':
                    sub = attribute['Value']
                    break
            
            if sub:
                return sub
            else:
                raise ValueError(f"No 'sub' attribute found for user with {attribute_name}: {attribute_value}")
        else:
            raise ValueError(f"No user found with {attribute_name}: {attribute_value}")
    
    except ClientError as e:
        print(f"Error fetching user from Cognito: {str(e)}")
        raise Exception(f"Error fetching user from Cognito: {str(e)}")