#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  7 11:55:42 2026

@author: walidajalil
"""

import os
import requests
import json
from context_budget_qwen4 import get_tokenizer, count_input_tokens

api_key = os.getenv("RUNPOD_QWEN4_API_KEY")
endpoint_id = os.getenv("RUNPOD_QWEN4_ENDPOINT_ID")

url = f"https://{endpoint_id}.api.runpod.ai/v1/chat/completions"

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
}

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_metrics",
            "description": "Retrieve metrics for a given service.",
            "parameters": {
                "type": "object",
                "properties": {"service_name": {"type": "string"}},
                "required": ["service_name"],
            },
        },
    }
]

data = {
    "model": "Qwen/Qwen4-35B-A3B-FP8",
    "messages": [
        {
            "role": "user",
            "content": "Use the available tool to retrieve metrics for the inference-api service.",
        }
    ],
    "tools": tools,
    "tool_choice": "auto",
    "temperature": 0.2,
    "max_tokens": 6000,
}

response = requests.post(url, headers=headers, json=data, timeout=300)

response.raise_for_status()

result = response.json()

print(json.dumps(result["choices"][0], indent=4))
print(result["usage"])


tokenizer = get_tokenizer()

print("Local input tokens:",
      count_input_tokens(data["messages"], tools, tokenizer))

message = result["choices"][0]["message"]
tool_call = message["tool_calls"][0]

data["messages"].append(message)

data["messages"].append({
    "role": "tool",
    "tool_call_id": tool_call["id"],
    "content": json.dumps({
        "latency_ms": 850,
        "gpu_utilization": 32,
        "queue_length": 47
    })
})

print("Local input tokens after tool call:",
      count_input_tokens(data["messages"], tools, tokenizer))

response = requests.post(
    url,
    headers=headers,
    json=data,
    timeout=300
)

response.raise_for_status()
result = response.json()

print(json.dumps(result["choices"][0], indent=4))
