from dotenv import load_dotenv
from langfuse import get_client

load_dotenv(override=True)
langfuse = get_client()

with langfuse.start_as_current_observation(as_type="span", name="hello-test") as span:
    span.update(input="hello", output="it works")

langfuse.flush()
print("Sent. Check your Langfuse dashboard.")
