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
