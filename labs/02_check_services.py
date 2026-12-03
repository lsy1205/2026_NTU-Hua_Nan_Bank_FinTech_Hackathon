import boto3
from botocore.exceptions import BotoCoreError, ClientError

session = boto3.Session(region_name="us-west-2")

services = {
    "S3": ("s3", "list_buckets", {}),
    "DynamoDB": ("dynamodb", "list_tables", {}),
    "Lambda": ("lambda", "list_functions", {}),
    "Bedrock": ("bedrock", "list_foundation_models", {}),
    "Amplify": ("amplify", "list_apps", {}),
    "AppSync": ("appsync", "list_graphql_apis", {}),
    "API Gateway": ("apigatewayv2", "get_apis", {}),
    "Cognito": (
        "cognito-idp",
        "list_user_pools",
        {"MaxResults": 10}
    ),
    "CloudWatch": (
        "logs",
        "describe_log_groups",
        {"limit": 1}
    ),
    "Transcribe": (
        "transcribe",
        "list_transcription_jobs",
        {}
    ),
    "Textract": ("textract", "list_adapters", {}),
    "Knowledge Bases": (
        "bedrock-agent",
        "list_knowledge_bases",
        {}
    ),
    "EC2": ("ec2", "describe_instances", {}),
    "RDS": ("rds", "describe_db_instances", {}),
    "SageMaker": ("sagemaker", "list_endpoints", {}),
}

print(f"Region: {session.region_name}")
print("-" * 60)

for name, (service, operation, params) in services.items():
    try:
        client = session.client(service)
        method = getattr(client, operation)
        method(**params)

        print(f"{name:<20} [OK]")

    except ClientError as e:
        error = e.response["Error"]["Code"]
        print(f"{name:<20} [FAILED] {error}")

    except (BotoCoreError, AttributeError) as e:
        print(f"{name:<20} [ERROR] {e}")

print("-" * 60)