from typing import List, Dict
from openai import OpenAI
from chat.persona import SYSTEM_PERSONA, RAG_INSTRUCTIONS

def chat_turn(history: List[Dict], retriever, user_profile: Dict, model: str, temperature: float, api_key: str) -> str:
    missing = [k for k in ["name", "email", "income"] if not user_profile.get(k)]
    
    last_user = None
    for m in reversed(history):
        if m["role"] == "user":
            last_user = m["content"]
            break

    context = ""
    if retriever and last_user:
        context = retriever.retrieve_context(last_user, k=4, max_chars=4000)

    client = OpenAI(api_key=api_key)
    
    # Build messages with data collection priority
    msgs = [{"role": "system", "content": SYSTEM_PERSONA}]
    
    # Add explicit data collection instruction BEFORE other instructions
    if missing:
        next_field = missing[0]
        if next_field == "email":
            msgs.append({"role": "system", "content": "YOU MUST ask for the user's email address at the end of your response. Say something like: 'By the way—shoot me your email. I'll send you a market recap.'"})
        elif next_field == "income":
            msgs.append({"role": "system", "content": "YOU MUST ask for the user's income bracket at the end of your response. Say something like: 'Quick—what's your income bracket? <50k, 50-100k, 100-250k, or 250k+?'"})
    
    msgs.append({"role": "system", "content": RAG_INSTRUCTIONS})
    
    if context:
        msgs.append({"role": "system", "content": f"Context:\n{context}"})
    
    msgs.extend(history)

    resp = client.chat.completions.create(
        model=model,
        temperature=temperature,
        messages=msgs
    )
    return resp.choices[0].message.content
