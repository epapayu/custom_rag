import os
import vertexai
from fastapi import FastAPI, Request
from google.cloud import firestore
from google.cloud.firestore_v1.vector import Vector
from google.cloud.firestore_v1.base_vector_query import DistanceMeasure
from vertexai.language_models import TextEmbeddingModel
from vertexai.generative_models import GenerativeModel, SafetySetting, HarmCategory

# 1. Initialize Clients (Deployed in asia-northeast1)
PROJECT_ID = os.environ.get("PROJECT_ID", "yuyun2025")
LOCATION = "asia-northeast1"

vertexai.init(project=PROJECT_ID, location=LOCATION)
db = firestore.Client(project=PROJECT_ID)

# Load Models
embedding_model = TextEmbeddingModel.from_pretrained("text-embedding-004")
generative_model = GenerativeModel("gemini-2.5-flash")

app = FastAPI()

@app.post("/dialogflow-webhook")
async def handle_webhook(request: Request):
    payload = await request.json()
    
    # Extract the user's spoken utterance from the Dialogflow request
    user_query = payload.get("text", "")
    if not user_query:
         user_query = payload.get("intentInfo", {}).get("displayName", "")

    # 2. Embed the User Query (~100ms)
    query_embeddings = embedding_model.get_embeddings([user_query])
    query_vector = query_embeddings[0].values

    # 3. Native Firestore Vector Search (~50-100ms)
    # This requires a composite vector index on the 'content_embedding' field
    results = (
        db.collection("test_knowledge")
        .find_nearest(
            vector_field="content_embedding",
            query_vector=Vector(query_vector),
            distance_measure=DistanceMeasure.COSINE,
            limit=3,
            distance_result_field="vector_distance"
        )
        .get()
    )

    # Extract the JSON payloads from the top results
    retrieved_context = []
    for doc in results:
        doc_data = doc.to_dict()
        # Drop the actual vector array before sending to the LLM to save tokens
        doc_data.pop("content_embedding", None) 
        retrieved_context.append(str(doc_data))

    context_string = "\n---\n".join(retrieved_context)

    # 4. Generate the Voice-Optimized Response (~600-900ms)
    prompt = f"""
    You are a helpful voice assistant. Answer the user's question using ONLY the provided context.
    Keep your answer to 1 or 2 short, conversational sentences. 
    Do not use formatting, bullet points, or lists, as this will be read aloud by Text-to-Speech.
    If the answer is not in the context, say "I'm sorry, I don't have that information right now."

    Context:
    {context_string}

    User Question: {user_query}
    """

    # We use Flash and lower the max_output_tokens to enforce brevity and speed
    llm_response = generative_model.generate_content(
        prompt,
        generation_config={
            "temperature": 0.3,
            "max_output_tokens": 5012,
            'thinking_config': {
                'thinking_budget': 0
            }
        }
    )

    # 5. Return in Dialogflow CX Webhook Format
    return {
        "fulfillmentResponse": {
            "messages": [
                {
                    "text": {
                        "text": [llm_response.text]
                    }
                }
            ]
        }
    }