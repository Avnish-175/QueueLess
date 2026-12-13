"""Explicit allow-listed tool definitions for Ollama native tool calling."""

READ_ONLY_TOOLS = {
    "get_my_active_tokens",
    "get_queue_status",
    "get_token_details",
    "get_wait_time_estimate",
    "get_organization_queue_summary",
}

MUTATION_TOOLS = {
    "call_next_token",
    "start_token_service",
    "complete_token_service",
    "skip_token",
    "recall_token",
}

ALLOWED_TOOLS = READ_ONLY_TOOLS | MUTATION_TOOLS

OLLAMA_TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "get_my_active_tokens",
            "description": "Get the authenticated user's active queue tokens.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_queue_status",
            "description": "Get live status and waiting count for a specific queue.",
            "parameters": {
                "type": "object",
                "properties": {
                    "queue_id": {"type": "string", "description": "UUID of the queue"}
                },
                "required": ["queue_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_token_details",
            "description": "Get details for a specific token owned by the user or their org.",
            "parameters": {
                "type": "object",
                "properties": {
                    "token_id": {"type": "string", "description": "UUID of the token"}
                },
                "required": ["token_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_wait_time_estimate",
            "description": "Get ML or fallback wait-time estimate for an active token.",
            "parameters": {
                "type": "object",
                "properties": {
                    "token_id": {"type": "string", "description": "UUID of the token"}
                },
                "required": ["token_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_organization_queue_summary",
            "description": "Get today's queue summary for an organization (staff/admin only).",
            "parameters": {
                "type": "object",
                "properties": {
                    "organization_id": {
                        "type": "string",
                        "description": "UUID of the organization",
                    }
                },
                "required": ["organization_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "call_next_token",
            "description": "Propose calling the next waiting token at an open counter (requires approval).",
            "parameters": {
                "type": "object",
                "properties": {
                    "organization_id": {"type": "string", "description": "Organization UUID"},
                    "counter_id": {"type": "string", "description": "Counter UUID"},
                },
                "required": ["organization_id", "counter_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "start_token_service",
            "description": "Propose starting service for a called token (requires approval).",
            "parameters": {
                "type": "object",
                "properties": {
                    "organization_id": {"type": "string", "description": "Organization UUID"},
                    "token_id": {"type": "string", "description": "Token UUID"},
                },
                "required": ["organization_id", "token_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_token_service",
            "description": "Propose completing service for a serving token (requires approval).",
            "parameters": {
                "type": "object",
                "properties": {
                    "organization_id": {"type": "string", "description": "Organization UUID"},
                    "token_id": {"type": "string", "description": "Token UUID"},
                },
                "required": ["organization_id", "token_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "skip_token",
            "description": "Propose skipping a waiting or called token (requires approval).",
            "parameters": {
                "type": "object",
                "properties": {
                    "organization_id": {"type": "string", "description": "Organization UUID"},
                    "token_id": {"type": "string", "description": "Token UUID"},
                },
                "required": ["organization_id", "token_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recall_token",
            "description": "Propose recalling a called token (requires approval).",
            "parameters": {
                "type": "object",
                "properties": {
                    "organization_id": {"type": "string", "description": "Organization UUID"},
                    "token_id": {"type": "string", "description": "Token UUID"},
                },
                "required": ["organization_id", "token_id"],
            },
        },
    },
]
