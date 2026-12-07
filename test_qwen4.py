#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec  6 16:41:56 2026

@author: walidajalil
"""

import os
import requests

api_key = os.getenv("RUNPOD_QWEN4_API_KEY")
endpoint_id = os.getenv("RUNPOD_QWEN4_ENDPOINT_ID")

print("API key loaded:", bool(api_key))
print("Endpoint ID:", endpoint_id)

url = f"https://{endpoint_id}.api.runpod.ai/v1/chat/completions"

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
}

data = {
    "model": "Qwen/Qwen4-35B-A3B-FP8",
    "messages": [
        {
            "role": "user",
            "content": "Explain the difference between BM25 and dense retrieval.",
        }
    ],
    "temperature": 0.2,
    "max_tokens": 2000,
}

response = requests.post(url, headers=headers, json=data, timeout=300)

print(response.status_code)
print(response.text)


response.raise_for_status()

result = response.json()

print(result["choices"][0]["message"])
print(result.get("usage"))
