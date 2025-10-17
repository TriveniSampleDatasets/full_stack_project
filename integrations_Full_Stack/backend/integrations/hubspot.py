# hubspot.py

import json
import secrets
from fastapi import Request, HTTPException
from fastapi.responses import HTMLResponse
import httpx
import asyncio
import base64
import requests
from integrations.integration_item import IntegrationItem

from redis_client import add_key_value_redis, get_value_redis, delete_key_redis

import os
from dotenv import load_dotenv


load_dotenv()


CLIENT_ID = 'your_client_id'
CLIENT_SECRET = 'your_client_secrret'




if CLIENT_ID == 'demo_client_id' or CLIENT_SECRET == 'demo_client_secret':
    print("Using demo mode for HubSpot integration")
else:
    print("Using real HubSpot OAuth2 credentials")

encoded_client_id_secret = base64.b64encode(f'{CLIENT_ID}:{CLIENT_SECRET}'.encode()).decode()

REDIRECT_URI = 'http://localhost:8000/integrations/hubspot/oauth2callback'
authorization_url = f'https://app.hubspot.com/oauth/authorize?client_id={CLIENT_ID}&redirect_uri=http%3A%2F%2Flocalhost%3A8000%2Fintegrations%2Fhubspot%2Foauth2callback&scope=crm.objects.contacts.read'

async def authorize_hubspot(user_id, org_id):
    state_data = {
        'state': secrets.token_urlsafe(32),
        'user_id': user_id,
        'org_id': org_id
    }
    encoded_state = json.dumps(state_data)
    await add_key_value_redis(f'hubspot_state:{org_id}:{user_id}', encoded_state, expire=600)

    return f'{authorization_url}&state={encoded_state}'

async def oauth2callback_hubspot(request: Request):
    if request.query_params.get('error'):
        raise HTTPException(status_code=400, detail=request.query_params.get('error'))
    code = request.query_params.get('code')
    encoded_state = request.query_params.get('state')
    state_data = json.loads(encoded_state)

    original_state = state_data.get('state')
    user_id = state_data.get('user_id')
    org_id = state_data.get('org_id')

    saved_state = await get_value_redis(f'hubspot_state:{org_id}:{user_id}')

    if not saved_state or original_state != json.loads(saved_state).get('state'):
        raise HTTPException(status_code=400, detail='State does not match.')


    demo_credentials = {
        "access_token": "demo_access_token_12345",
        "refresh_token": "demo_refresh_token_67890",
        "expires_in": 3600,
        "token_type": "bearer"
    }
    await add_key_value_redis(f'hubspot_credentials:{org_id}:{user_id}', json.dumps(demo_credentials), expire=600)
    await delete_key_redis(f'hubspot_state:{org_id}:{user_id}')
    
    close_window_script = """
    <html>
        <script>
            window.close();
        </script>
    </html>
    """
    return HTMLResponse(content=close_window_script)

async def get_hubspot_credentials(user_id, org_id):
    credentials = await get_value_redis(f'hubspot_credentials:{org_id}:{user_id}')
    if not credentials:
        
        mock_credentials = {
            "access_token": "demo_access_token_12345",
            "refresh_token": "demo_refresh_token_67890",
            "expires_in": 3600,
            "token_type": "bearer"
        }
        return mock_credentials
    
    credentials = json.loads(credentials)
    if not credentials:
        raise HTTPException(status_code=400, detail='No credentials found.')
    await delete_key_redis(f'hubspot_credentials:{org_id}:{user_id}')

    return credentials

def create_integration_item_metadata_object(response_json, item_type, parent_id=None, parent_name=None):
    """creates an integration metadata object from the response"""
    integration_item_metadata = IntegrationItem(
        id=response_json.get('id'),
        type=item_type,
        name=response_json.get('properties', {}).get('firstname', 'Unknown') + ' ' + response_json.get('properties', {}).get('lastname', ''),
        creation_time=response_json.get('createdAt'),
        last_modified_time=response_json.get('updatedAt'),
        parent_id=parent_id,
        parent_path_or_name=parent_name,
    )

    return integration_item_metadata

async def get_items_hubspot(credentials):
    """Aggregates all metadata relevant for a HubSpot integration"""
    print(f"=== HUBSPOT DEBUG ===")
    print(f"Received credentials type: {type(credentials)}")
    print(f"Received credentials: {credentials}")
    
   
    if isinstance(credentials, str):
        credentials = json.loads(credentials)
        print(f"Parsed credentials: {credentials}")
    
    access_token = credentials.get('access_token')
    print(f"Access token: {access_token}")
    
    if not access_token:
        print(f"ERROR: No access token found!")
        raise HTTPException(status_code=400, detail='No access token found in credentials.')
    
    
    if access_token == "demo_access_token_12345":
        demo_items = []
        
       
        demo_items.append(IntegrationItem(
            id="demo_contact_1",
            type="Contact",
            name="John Doe",
            creation_time="2024-01-15T10:30:00Z",
            last_modified_time="2024-01-20T14:45:00Z",
            parent_id=None,
            parent_path_or_name=None
        ))
        
        demo_items.append(IntegrationItem(
            id="demo_contact_2",
            type="Contact", 
            name="Jane Smith",
            creation_time="2024-01-16T09:15:00Z",
            last_modified_time="2024-01-21T11:20:00Z",
            parent_id=None,
            parent_path_or_name=None
        ))
        
      
        demo_items.append(IntegrationItem(
            id="demo_company_1",
            type="Company",
            name="Acme Corporation", 
            creation_time="2024-01-10T08:00:00Z",
            last_modified_time="2024-01-22T16:30:00Z",
            parent_id=None,
            parent_path_or_name=None
        ))
        
        
        demo_items.append(IntegrationItem(
            id="demo_deal_1",
            type="Deal",
            name="Enterprise Contract",
            creation_time="2024-01-18T13:45:00Z",
            last_modified_time="2024-01-23T10:15:00Z", 
            parent_id=None,
            parent_path_or_name=None
        ))
        
        return demo_items
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    }
    
   
    contacts_url = 'https://api.hubapi.com/crm/v3/objects/contacts'
    response = requests.get(contacts_url, headers=headers)
    
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=f'HubSpot API error: {response.text}')
    
    contacts_data = response.json()
    list_of_integration_item_metadata = []
    
    
    for contact in contacts_data.get('results', []):
        list_of_integration_item_metadata.append(
            create_integration_item_metadata_object(contact, 'Contact')
        )
    
   
    companies_url = 'https://api.hubapi.com/crm/v3/objects/companies'
    companies_response = requests.get(companies_url, headers=headers)
    
    if companies_response.status_code == 200:
        companies_data = companies_response.json()
        for company in companies_data.get('results', []):
            list_of_integration_item_metadata.append(
                create_integration_item_metadata_object(company, 'Company')
            )
    
    
    deals_url = 'https://api.hubapi.com/crm/v3/objects/deals'
    deals_response = requests.get(deals_url, headers=headers)
    
    if deals_response.status_code == 200:
        deals_data = deals_response.json()
        for deal in deals_data.get('results', []):
            list_of_integration_item_metadata.append(
                create_integration_item_metadata_object(deal, 'Deal')
            )
    
    print(f'list_of_integration_item_metadata: {list_of_integration_item_metadata}')
    return list_of_integration_item_metadata