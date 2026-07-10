# Transactions AI

A single Lambda that turns forwarded bank notification emails into structured DynamoDB records — no bank integrations, no per-bank parsing code, no manual entry. Clone it, point it at your own AWS account, and it's yours.

Forward a bank purchase notification (e.g. "DAVIVIENDA: Compra por $33,470 en FALABELLA...") to a dedicated inbox address, and this function extracts a clean, typed transaction record and stores it — categorized by an AI model, with no bank-specific code to write or maintain.

## How it works

```
Bank sends purchase notification email
        ↓
You forward it to a unique inbox (e.g. your-uuid@yourdomain.com)
        ↓
Amazon SES receives it, drops the raw email in S3
        ↓
S3 ObjectCreated event triggers this Lambda
        ↓
Lambda parses the email, extracts the recipient UUID (= account identity)
        ↓
Pydantic AI + Amazon Bedrock (Nova Lite) extract structured data:
  transaction name, amount, date, category, type, notes
        ↓
Transaction is saved to DynamoDB, scoped to that UUID
```

No prompt engineering for the extraction step: the schema in [`models.py`](models.py) — a Pydantic model with field descriptions — is passed as the `output_type` to a `pydantic_ai.Agent`. The model reads whatever bank's email lands in the inbox and fills in the schema; there's nothing to adapt per bank or language.

## Deploy this on your own AWS account

Everything below happens entirely inside your AWS account — this repo has no dependency on any infrastructure of mine.

1. **Verify a domain (or subdomain) in Amazon SES**, and add a receipt rule that saves incoming mail to an S3 bucket.
2. **Request access to Amazon Nova** in the Bedrock console, in the region you plan to run in.
3. **Create a DynamoDB table** to hold transactions.
4. **Build and push the container image** (see `Dockerfile`) to ECR, and create the Lambda from it.
5. **Set these environment variables** on the Lambda:

   ```bash
   BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0
   AWS_REGION=us-east-1
   DYNAMO_TABLE_NAME=your-table-name
   # Optional — only needed for multi-user setups, see below
   # USER_POOL_ID=us-east-1_XXXXXXXXX
   ```

6. **Wire an S3 `ObjectCreated` trigger** to this Lambda.

That's it — forward yourself a bank email and a transaction should appear in your table.

### Single user vs. multi-user

By default, the UUID in the recipient address (`{uuid}@yourdomain.com`) *is* the account identifier — there's no auth system required to try this out. If you're building a single-user tool for yourself, pick any UUID, point your SES rule at `{that-uuid}@yourdomain.com`, and every email you forward there is scoped to that same owner.

If you're building this for multiple users, set `USER_POOL_ID` to an Amazon Cognito User Pool: the Lambda will then validate that the UUID corresponds to a real registered user (via [`cognito_service.py`](cognito_service.py)) before saving the transaction, so no one can invent an owner ID that isn't a real account. Wiring up per-user unique inbox addresses (e.g. one per Cognito `sub`) is up to your signup flow.

## Project layout

| File | Purpose |
|---|---|
| `app.py` | Lambda entry point — parses the S3 event, runs extraction, saves the result |
| `message_processor.py` | Pulls the raw email out of the S3 object, extracts the recipient UUID |
| `models.py` | Pydantic schema the AI model fills in |
| `transaction_model.py` | Internal transaction domain object |
| `dynamodb_service.py` | Persistence layer |
| `cognito_service.py` | Optional — validates a UUID against a Cognito User Pool for multi-user setups |

## Stack

- **AWS Lambda** (Python 3.11, container image) — compute
- **Amazon SES** — inbound email receiving
- **Amazon S3** — raw email storage / Lambda trigger source
- **Amazon Bedrock** (`amazon.nova-lite-v1:0`) — structured extraction via [Pydantic AI](https://ai.pydantic.dev/)
- **Amazon DynamoDB** — transaction storage
- **Amazon Cognito** *(optional)* — validates account ownership for multi-user setups
