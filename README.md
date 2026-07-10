# Transactions AI

A serverless Lambda that turns bank notification emails into structured expense records — no manual entry, no spreadsheet typing.

Forward a bank SMS/email notification (e.g. "DAVIVIENDA: Compra por $33,470 en FALABELLA...") to a personal inbox, and this function extracts a clean, typed transaction record and stores it — automatically categorized by an AI model.

## How it works

```
Bank sends purchase notification email
        ↓
User forwards it to their unique inbox (user-uuid@yourdomain.com)
        ↓
Amazon SES receives it, drops the raw email in S3
        ↓
S3 ObjectCreated event triggers this Lambda
        ↓
Lambda parses the email, extracts the recipient UUID (= user identity)
        ↓
Pydantic AI + Amazon Bedrock (Nova Lite) extract structured data:
  transaction name, amount, date, category, type, notes
        ↓
Transaction is saved to DynamoDB, scoped to that user
```

No prompt engineering required for the extraction itself — the schema in [`models.py`](models.py) (a Pydantic model with field descriptions) is passed as the `output_type` to a `pydantic_ai.Agent`, which handles getting structured, validated JSON back from the model.

## Stack

- **AWS Lambda** (Python 3.11) — compute
- **Amazon SES** — inbound email receiving
- **Amazon S3** — raw email storage / Lambda trigger source
- **Amazon Bedrock** (`amazon.nova-lite-v1:0`) — structured data extraction via [Pydantic AI](https://ai.pydantic.dev/)
- **Amazon DynamoDB** — transaction storage
- **Amazon Cognito** — maps the unique inbound email address to a user

## Project layout

| File | Purpose |
|---|---|
| `app.py` | Lambda entry point — routes S3 and HTTP events |
| `message_processor.py` | Parses the raw email out of the S3 object, extracts the user UUID |
| `models.py` | Pydantic schema the AI model must fill in |
| `transaction_model.py` | Internal transaction domain object |
| `dynamodb_service.py` | Persistence layer |
| `cognito_service.py` | Looks up the Cognito user `sub` for a given email/phone |
| `utils.py` | Small HTTP/response helpers |

## Running it yourself

1. Set up SES to receive mail for a domain you control and drop it into an S3 bucket.
2. Configure an S3 `ObjectCreated` trigger pointing at this Lambda.
3. In the Bedrock console, request access to the Nova models in your region.
4. Set environment variables:

   ```bash
   USER_POOL_ID=us-east-1_XXXXXXXXX
   BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0
   AWS_REGION=us-east-1
   DYNAMO_TABLE_NAME=your-table-name
   ```

5. Build and push the container image (see `Dockerfile`) to ECR and point the Lambda at it.

## Why Bedrock

This was migrated from an OpenAI-backed setup to Amazon Bedrock so the whole pipeline — ingestion, storage, and inference — stays inside AWS Free Tier-eligible services, with no external API key to manage.
