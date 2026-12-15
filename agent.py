import os
import json
import logging
import time
import uuid

import requests
from dotenv import load_dotenv
from verilit.security.redact import redact_text

load_dotenv()

WATSONX_API_KEY = os.getenv("WATSONX_API_KEY")
WATSONX_PROJECT_ID = os.getenv("WATSONX_PROJECT_ID")
OPENALEX_API_KEY = os.getenv("OPENALEX_API_KEY")

WATSONX_CHAT_URL = "https://us-south.ml.cloud.ibm.com/ml/v1/text/chat?version=2024-03-19"
IAM_TOKEN_URL = "https://iam.cloud.ibm.com/identity/token"
MODEL_ID = "ibm/granite-4-h-small"

_cached_token = {"token": None, "expires_at": 0}


def get_iam_token() -> str:
    """Fetch and cache IBM Cloud IAM Bearer token."""
    now = time.time()
    if _cached_token["token"] and now < _cached_token["expires_at"] - 60:
        return _cached_token["token"]

    resp = requests.post(
        IAM_TOKEN_URL,
        data={
            "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
            "apikey": WATSONX_API_KEY,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=20,
    )
    resp.raise_for_status()
    payload = resp.json()
    _cached_token["token"] = payload["access_token"]
    _cached_token["expires_at"] = now + int(payload.get("expires_in", 3600))
    return _cached_token["token"]


def reconstruct_abstract(inverted_index: dict) -> str:
    """Reconstruct plain-text abstract from OpenAlex abstract_inverted_index."""
    if not inverted_index:
        return ""
    position_word = {}
    for word, positions in inverted_index.items():
        for pos in positions:
            position_word[pos] = word
    return " ".join(position_word[i] for i in sorted(position_word))


_logger = logging.getLogger(__name__)


def search_openalex_papers(query: str, max_results: int = 5) -> dict:
    """Search OpenAlex works and return verified metadata + reconstructed abstracts."""
    max_results = max(1, min(int(max_results), 8))
    params: dict = {
        "search": query,
        "per-page": max_results,
    }
    headers: dict = {"User-Agent": "CiteTrail-ResearchAgent/1.0"}
    if OPENALEX_API_KEY:
        headers["Authorization"] = f"Bearer {OPENALEX_API_KEY}"
    try:
        resp = requests.get(
            "https://api.openalex.org/works",
            params=params,
            headers=headers,
            timeout=20,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        trace_id = uuid.uuid4().hex[:8]
        _logger.error("OpenAlex request failed [trace=%s]: %s", trace_id, redact_text(str(exc)))
        raise RuntimeError(f"OpenAlex retrieval failed (trace {trace_id}).") from None
    data = resp.json()

    papers = []
    for idx, work in enumerate(data.get("results", []), 1):
        abstract_text = reconstruct_abstract(work.get("abstract_inverted_index"))
        authors = [
            a.get("author", {}).get("display_name")
            for a in work.get("authorships", [])[:4]
            if a.get("author", {}).get("display_name")
        ]
        papers.append({
            "ref_id": f"P{idx}",
            "openalex_id": work.get("id"),
            "title": work.get("title"),
            "authors": authors,
            "year": work.get("publication_year"),
            "doi": work.get("doi"),
            "cited_by_count": work.get("cited_by_count", 0),
            "abstract": abstract_text if abstract_text else "No abstract available in OpenAlex.",
        })

    return {
        "query_used": query,
        "total_matches_in_openalex": data.get("meta", {}).get("count", 0),
        "returned_count": len(papers),
        "papers": papers,
    }


TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "search_openalex_papers",
            "description": (
                "Search real peer-reviewed academic papers in OpenAlex by topic or keywords. "
                "Returns titles, authors, publication years, DOIs, OpenAlex IDs, and abstracts."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Concise academic search query, e.g., 'deep learning crop leaf disease detection'",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Number of papers to retrieve (1 to 8). Default 5.",
                    },
                },
                "required": ["query"],
            },
        },
    }
]

SYSTEM_PROMPT = """You are CiteTrail, an Evidence-Locked Research Assistant.
STRICT RULES:
1. You MUST call the `search_openalex_papers` tool before answering any scientific or literature question.
2. Base your answer EXCLUSIVELY on the papers returned by `search_openalex_papers`. Never invent papers, DOIs, authors, metrics, or claims not present in the retrieved abstracts/metadata.
3. Cite every factual claim inline using the paper's reference tag and title/year, e.g. [P1 - Title, Year].
4. If the retrieved abstracts do not contain enough evidence to answer a part of the user's question, explicitly state: "Insufficient evidence in retrieved OpenAlex abstracts."
5. End your response with a clean "Verified Sources" list showing each cited paper's Ref ID, Title, Year, DOI, and OpenAlex ID."""


def parse_tool_args(raw_args) -> dict:
    """Safely unwrap single- or double-JSON-encoded tool arguments from Granite."""
    parsed = raw_args
    while isinstance(parsed, str):
        parsed = json.loads(parsed)
    return parsed if isinstance(parsed, dict) else {}


def call_granite(messages: list, use_tools: bool = True) -> dict:
    """Send a chat completion request to IBM watsonx.ai Granite."""
    token = get_iam_token()
    payload = {
        "model_id": MODEL_ID,
        "project_id": WATSONX_PROJECT_ID,
        "messages": messages,
        "max_tokens": 1500,
        "temperature": 0.1,
    }
    if use_tools:
        payload["tools"] = TOOLS_SCHEMA
        payload["tool_choice"] = "auto"

    resp = requests.post(
        WATSONX_CHAT_URL,
        json=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        timeout=45,
    )
    resp.raise_for_status()
    return resp.json()


def run_citetrail_query(user_question: str) -> dict:
    """Execute full Granite -> OpenAlex Tool -> Granite Evidence-Locked Round-Trip."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_question},
    ]

    first_res = call_granite(messages, use_tools=True)
    choice = first_res["choices"][0]
    assistant_msg = choice["message"]
    tool_calls = assistant_msg.get("tool_calls") or []

    retrieved_evidence = []

    if not tool_calls:
        return {
            "answer": assistant_msg.get("content", ""),
            "tool_called": False,
            "evidence": [],
        }

    messages.append({
        "role": "assistant",
        "content": assistant_msg.get("content") or "",
        "tool_calls": tool_calls,
    })

    for tc in tool_calls:
        fn_name = tc["function"]["name"]
        fn_args = parse_tool_args(tc["function"].get("arguments", "{}"))

        if fn_name == "search_openalex_papers":
            tool_output = search_openalex_papers(
                query=fn_args.get("query", user_question),
                max_results=fn_args.get("max_results", 5),
            )
            retrieved_evidence.extend(tool_output.get("papers", []))
        else:
            tool_output = {"error": f"Unknown tool: {fn_name}"}

        messages.append({
            "role": "tool",
            "tool_call_id": tc["id"],
            "name": fn_name,
            "content": json.dumps(tool_output),
        })

    second_res = call_granite(messages, use_tools=False)
    final_answer = second_res["choices"][0]["message"].get("content", "")

    return {
        "answer": final_answer,
        "tool_called": True,
        "evidence": retrieved_evidence,
    }


if __name__ == "__main__":
    test_q = "What deep learning architectures are used for crop disease detection in recent papers?"
    print("Running CiteTrail Round-Trip Test...\n")
    result = run_citetrail_query(test_q)
    print("Tool Called:", result["tool_called"])
    print("Papers Retrieved:", len(result["evidence"]))
    print("\n=== EVIDENCE-LOCKED ANSWER ===\n")
    print(result["answer"])
