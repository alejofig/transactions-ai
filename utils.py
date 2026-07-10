import json

import requests

def build_response(status_code, json_content):
        return {
        'statusCode': status_code,
        "headers": {
            "Content-Type": "text/html;charset=UTF-8",
            "charset": "UTF-8",
            "Access-Control-Allow-Origin": "*"
        },
        'body': json_content
    }

def validate_healthcheck(event, WHATS_VERIFICATION_TOKEN ):
    if('queryStringParameters' in event and 'hub.challenge' in event['queryStringParameters']):
        print(event['queryStringParameters'])
        print("Token challenge")
        if(event['queryStringParameters']['hub.verify_token'] == WHATS_VERIFICATION_TOKEN):
            print("Token verified")
            print(event['queryStringParameters']['hub.challenge'])
            response = event['queryStringParameters']['hub.challenge']
        else:
            response = ''
    else:
        print("Not challenge related")
        response = '<html><head></head><body> No key, no fun!</body></html>'
    return response



def normalize_phone(phone):
    ### Country specific changes required on phone numbers
    
    ### Mexico specific, remove 1 after 52
    if(phone[0:2]=='52' and phone[2] == '1'):
        normalized = phone[0:2] + phone[3:]
    else:
        normalized  = phone
    return normalized
    ### End Mexico specific

def whatsapp_response(phone, whats_token, phone_id, message):
    URL = f'https://graph.facebook.com/v20.0/{phone_id}/messages'
    print(whats_token)
    headers = {
        'Authorization': f'Bearer {whats_token}',
        'Content-Type': 'application/json'
    }
    payload = json.dumps({
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {
            "body": message  
        }
    })    
    response = requests.post(URL, headers=headers, data=payload)
    responsejson = response.json()
    
    print("Response: " + str(responsejson))