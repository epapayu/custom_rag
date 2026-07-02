# Custom RAG Webhook for Dialogflow CX

This repository contains a lightweight, low-latency Custom Retrieval-Augmented Generation (RAG) system built with **FastAPI**, **Google Cloud Firestore (Vector Search)**, and **Vertex AI (Gemini 2.5 Flash & Text Embedding-004)**.

It is specifically designed and optimized to serve as a voice-friendly webhook for **Dialogflow CX** agents.

---

## Architecture Overview

```mermaid
graph TD
    DF[Dialogflow CX / User] -->|1. Webhook Post Request| API[FastAPI Webhook /dialogflow-webhook]
    API -->|2. Generate Query Embedding| GEM[Vertex AI text-embedding-004]
    API -->|3. Cosine Vector Search| FS[(Firestore test_knowledge Collection)]
    FS -->|4. Top 3 Documents| API
    API -->|5. Grounded Prompt| LLM[Vertex AI gemini-2.5-flash]
    LLM -->|6. Concise Voice Response| API
    API -->|7. JSON Response| DF
```

1. **Dialogflow CX** forwards the user's spoken utterance to the `/dialogflow-webhook` endpoint.
2. The application uses Vertex AI's `text-embedding-004` to embed the user query.
3. A native **Firestore Vector Search** is executed against the `test_knowledge` collection to retrieve the top 3 most relevant documents.
4. The retrieved document contents (excluding vector arrays to optimize payload/tokens) are compiled into a voice-optimized prompt.
5. **Gemini 2.5 Flash** generates a concise, 1-2 sentence conversational response without complex formatting, lists, or markdown (so it can be read cleanly by Text-to-Speech).
6. The response is returned matching the Dialogflow CX Webhook format.

---

## File Structure

- [main.py](file:///usr/local/google/home/pangyun/Projects/custom-rag/main.py): The FastAPI application code implementing the webhook handler.
- [Test_custom_rag.ipynb](file:///usr/local/google/home/pangyun/Projects/custom-rag/Test_custom_rag.ipynb): Jupyter Notebook used for setting up sample data, triggering composite index generation, and locally testing the RAG pipeline.
- [requirements.txt](file:///usr/local/google/home/pangyun/Projects/custom-rag/requirements.txt): List of Python dependencies.

---

## Prerequisites

Before deploying, ensure you have:
1. A Google Cloud Project (e.g., `yuyun2025`).
2. Firestore database initialized in **Native Mode**.
3. Enabled the following Google Cloud APIs:
   - Vertex AI API (`aiplatform.googleapis.com`)
   - Firestore API (`firestore.googleapis.com`)
   - Cloud Run Admin API (`run.googleapis.com`)
   - Cloud Build API (`cloudbuild.googleapis.com`)

---

## Step 1: Local Setup & Testing (Jupyter Notebook)

The [Test_custom_rag.ipynb](file:///usr/local/google/home/pangyun/Projects/custom-rag/Test_custom_rag.ipynb) notebook is your sandbox for importing data and verifying the vector query logic.

### 1. Ingest Sample Knowledge
Run the first section of the notebook to initialize the Firestore connection and upload the sample database (e.g., store hours, return policies, rewards details) into a collection named `test_knowledge`. 

### 2. Create the Firestore Vector Index
In order to run native vector searches, you must create a composite vector index on the `content_embedding` field of your collection. You can create it by running the following command in your terminal (or executing the cell inside the notebook):

```bash
gcloud firestore indexes composite create \
    --project=yuyun2025 \
    --collection-group=test_knowledge \
    --query-scope=COLLECTION \
    --field-config=vector-config='{"dimension":"768","flat": "{}"}',field-path=content_embedding
```

> [!NOTE]
> Index creation can take up to 5-10 minutes. You can check its progress in the Google Cloud Console under **Firestore > Indexes**.

### 3. Run Test Queries
Once the index status is active, uncomment and run the test queries cell in the notebook to verify that the RAG pipeline is working locally.

---

## Step 2: Deploying the Webhook to Cloud Run

We deploy the FastAPI application to **Cloud Run** so that Dialogflow CX can access the webhook over a secure, publicly accessible HTTPS URL.

### 1. Create a `Dockerfile`
To guarantee a consistent execution environment, create a `Dockerfile` in the root of the project:

```dockerfile
FROM python:3.11-slim

# Force stdin, stdout and stderr to be totally unbuffered
ENV PYTHONUNBUFFERED True

# Set directory for application code
WORKDIR /app
COPY . ./

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Run uvicorn server on container startup. Cloud Run injects the $PORT environment variable.
CMD exec uvicorn main:app --host 0.0.0.0 --port $PORT
```

### 2. Deploy Using gcloud CLI
Deploy directly from your local source directory. The command will upload the code to Cloud Build, build the container, and deploy it to Cloud Run.

```bash
gcloud run deploy custom-rag \
    --source . \
    --region asia-northeast1 \
    --allow-unauthenticated \
    --set-env-vars PROJECT_ID="yuyun2025"
```

*Replace `yuyun2025` with your actual Google Cloud Project ID.*

### 3. Retrieve the URL
Once the deployment finishes, the terminal will print a service URL (e.g., `https://custom-rag-xxxxxx-an.a.run.app`). The webhook path is `/dialogflow-webhook`.

Your final webhook URL will look like:
`https://custom-rag-xxxxxx-an.a.run.app/dialogflow-webhook`

### 4. Test the Webhook using `curl`

You can verify that the webhook is running and responding correctly by triggering a POST request using `curl`:

**Testing Local Deployment:**
Ensure your local server is running (e.g., `uvicorn main:app --port 8080`), then run:
```bash
curl -X POST http://localhost:8080/dialogflow-webhook \
     -H "Content-Type: application/json" \
     -d '{"text": "What are the store hours in Tokyo?"}'
```

**Testing Cloud Run Deployment:**
```bash
curl -X POST https://custom-rag-xxxxxx-an.a.run.app/dialogflow-webhook \
     -H "Content-Type: application/json" \
     -d '{"text": "What are the store hours in Tokyo?"}'
```

**Expected JSON Response:**
```json
{
  "fulfillmentResponse": {
    "messages": [
      {
        "text": {
          "text": [
            "Our Tokyo flagship store is open Monday through Saturday from 9:00 AM to 9:00 PM, and Sundays from 10:00 AM to 8:00 PM."
          ]
        }
      }
    ]
  }
}
```

---

## Step 3: Register in Dialogflow CX

1. Open the Dialogflow CX Console.
2. Select your Agent.
3. Navigate to **Manage > Webhooks** and click **Create**.
4. Set the **Display Name** (e.g., `Custom-RAG-Webhook`).
5. Set the **Webhook URL** to the URL retrieved from the Cloud Run deployment.
6. Save and configure your agent routes or event handlers to trigger the webhook when answering user questions.

![alt text](image.png)
