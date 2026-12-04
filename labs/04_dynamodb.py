import boto3
import os
from dotenv import load_dotenv

load_dotenv()

dynamodb = boto3.resource(
    "dynamodb",
    region_name=os.environ["AWS_REGION"]
)

table = dynamodb.Table(
    os.environ["DYNAMODB_TABLE_NAME"]
)

print("Table:", table.name)
print("Status:", table.table_status)

table.put_item(
    Item={
        "user_id": "lab-user001",
        "record_id": "ACCOUNT#B",
        "bank": "Mock Bank B",
        "balance": 30000,
        "currency": "TWD"
    }
)

print("[OK] Item created")

response = table.get_item(
    Key={
        "user_id": "lab-user001",
        "record_id": "ACCOUNT#B"
    },
    ConsistentRead=True
)

print("[OK] Item retrieved")
print(response.get("Item"))

response = table.update_item(
    Key={
        "user_id": "lab-user001",
        "record_id": "ACCOUNT#B"
    },
    UpdateExpression="SET balance = :value",
    ExpressionAttributeValues={
        ":value": 35000
    },
    ConditionExpression="attribute_exists(user_id)",
    ReturnValues="ALL_NEW"
)

print("[OK] Item updated")
print(response["Attributes"])

table.delete_item(
    Key={
        "user_id": "lab-user001",
        "record_id": "ACCOUNT#B"
    }
)

print("[OK] Item deleted")