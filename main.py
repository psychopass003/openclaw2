import os

import gradio as gr

import storage
from agent import run_agent
from auth import resolve_auth

storage.init_db()


def chat_fn(message, history):
    reply = run_agent(message, history)
    storage.log_message("user", message)
    storage.log_message("assistant", reply)
    return reply


def _load_history_for_ui():
    rows = storage.load_recent(200)
    pairs, pending_user = [], None
    for role, content in rows:
        if role == "user":
            pending_user = content
        elif role == "assistant" and pending_user is not None:
            pairs.append((pending_user, content))
            pending_user = None
    return pairs


demo = gr.ChatInterface(
    fn=chat_fn,
    title="Hermes Agent",
    description="Persistent agent running on a Hugging Face Space.",
    chatbot=gr.Chatbot(value=_load_history_for_ui()),
)

if __name__ == "__main__":
    demo.queue(max_size=32).launch(
        server_name="0.0.0.0",
        server_port=int(os.environ.get("PORT", "7860")),
        auth=resolve_auth(),
        auth_message="Hermes agent — sign in to chat.",
    )
