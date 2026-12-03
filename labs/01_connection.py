import boto3

session = boto3.Session(
    region_name="us-west-2"
)

sts = session.client("sts")

response = sts.get_caller_identity()

print("Connected to AWS!")
print("Region:", session.region_name)
print("Account:", response["Account"])
print("Identity:", response["Arn"])