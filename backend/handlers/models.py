"""The model client every handler uses: Gemini by default, Bedrock when LLM_PROVIDER=bedrock.

Both expose boto3's bedrock-runtime `converse(modelId, messages, inferenceConfig)` shape.
"""
import os


def client():
    if os.environ.get("LLM_PROVIDER") == "gemini":
        from handlers.gemini import GeminiClient
        return GeminiClient(os.environ["GEMINI_API_KEY"])
    import boto3
    from botocore.config import Config
    return boto3.client("bedrock-runtime", region_name=os.environ["BEDROCK_REGION"],
                        config=Config(read_timeout=300, retries={"max_attempts": 4, "mode": "adaptive"}))
