import boto3
import os
from dotenv import load_dotenv

load_dotenv()

bucket = os.environ["S3_BUCKET_NAME"]
region = os.environ["AWS_REGION"]

s3 = boto3.client("s3", region_name=region)

# 1. List objects
response = s3.list_objects_v2(Bucket=bucket)

print("=== Objects ===")

for obj in response.get("Contents", []):
    print(obj["Key"])

# 2. Upload a file
s3.upload_file(
    "data/test.json",
    bucket,
    "lab/test.json"
)

print("[OK] Upload successful")

# 3. Download a file
s3.download_file(
    bucket,
    "lab/test.json",
    "data/downloaded.json"
)

print("[OK] Download successful")

# 4. Read an object directly
response = s3.get_object(
    Bucket=bucket,
    Key="lab/test.json"
)

content = response["Body"].read().decode("utf-8")

print("=== Content ===")
print(content)

url = s3.generate_presigned_url(
    "get_object",
    Params={
        "Bucket": bucket,
        "Key": "lab/test.json"
    },
    ExpiresIn=300
)

print("\n=== Temporary URL ===")
print(url)