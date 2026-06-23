"""Gradio UI for document upload and Q&A."""

from __future__ import annotations

import os
import requests
import gradio as gr

from app.core.config import get_settings

settings = get_settings()


def get_api_base() -> str:
    """Build API base URL from current settings."""
    api_host = "127.0.0.1" if settings.api_host == "0.0.0.0" else settings.api_host
    return f"http://{api_host}:{settings.api_port}"


def upload_document(file) -> str:
    """Upload a document through the FastAPI backend."""
    if file is None:
        return "Please select a file to upload."

    try:
        with open(file.name, "rb") as handle:
            files = {"file": (file.name.split("\\")[-1], handle)}
            response = requests.post(f"{get_api_base()}/Upload-Document", files=files, timeout=120)
    except requests.RequestException as exc:
        return f"Upload failed: API unavailable ({exc})."

    if response.status_code != 200:
        return f"Upload failed: {response.text}"

    data = response.json()
    return (
        f"Upload successful\n"
        f"- Filename: {data.get('filename')}\n"
        f"- Document ID: {data.get('document_id')}\n"
        f"- Characters extracted: {data.get('characters_extracted')}\n"
        f"- Chunks indexed: {data.get('chunks_indexed')}"
    )


def ask_question(question: str) -> tuple[str, str]:
    """Ask a question through the agent workflow."""
    if not question.strip():
        return "Please enter a question.", ""

    try:
        response = requests.post(
            f"{get_api_base()}/ask-questions",
            json={"question": question},
            timeout=120,
        )
        if response.status_code == 404:
            response = requests.post(
                f"{get_api_base()}/ask-quesitons",
                json={"question": question},
                timeout=120,
            )
    except requests.RequestException as exc:
        return f"Request failed: API unavailable ({exc}).", ""

    if response.status_code != 200:
        return f"Request failed: {response.text}", ""

    data = response.json()
    answer = data.get("answer", "No response generated.")
    agent_details = ""
    if data.get("plan"):
        agent_details += f"### Planner\n{data['plan']}\n\n"
    if data.get("analysis"):
        agent_details += f"### Reasoning\n{data['analysis']}\n\n"

    return answer, agent_details


def get_monitoring_chart() -> dict:
    """Fetch monitoring summary for dashboard display."""
    try:
        response = requests.get(f"{get_api_base()}/monitoring/summary", timeout=30)
    except requests.RequestException:
        return {"Uploads": 0, "Questions": 0, "Matches": 0, "No Matches": 0}
    if response.status_code != 200:
        return {"Uploads": 0, "Questions": 0, "Matches": 0, "No Matches": 0}

    summary = response.json()
    return {
        "Uploads": summary.get("uploads", 0),
        "Questions": summary.get("questions", 0),
        "Matches": summary.get("matches", 0),
        "No Matches": summary.get("no_matches", 0),
    }


def build_ui() -> gr.Blocks:
    """Build the Gradio interface."""
    with gr.Blocks(title=settings.app_name) as demo:
        gr.Markdown(
            f"# {settings.app_name}\n"
            "Upload enterprise documents and ask natural language questions powered by "
            "RAG, LangGraph agents, and ChromaDB."
        )

        with gr.Tab("Upload Documents"):
            # Restrict file selector to common document formats (exclude JSON/YAML text-only uploads)
            file_input = gr.File(label="Upload PDF, TXT, CSV, or Excel", file_types=[".pdf", ".txt", ".csv", ".xlsx", ".xls"]) 
            upload_button = gr.Button("Upload Document", variant="primary")
            upload_output = gr.Textbox(label="Upload Status", lines=6)

            uploads_dropdown = gr.Dropdown(label="Uploaded Files", choices=[], value=None)
            refresh_uploads_btn = gr.Button("Refresh Uploads")
            delete_upload_btn = gr.Button("Delete Selected Upload", variant="danger")

            def fetch_uploads():
                try:
                    resp = requests.get(f"{get_api_base()}/uploads", timeout=10)
                    if resp.status_code == 200:
                        return resp.json().get("uploads", [])
                except Exception:
                    pass
                return []

            def upload_and_refresh(file):
                status = upload_document(file)
                files = fetch_uploads()
                return status, gr.update(choices=files, value=None)

            def delete_upload(filename: str):
                if not filename:
                    return "No file selected.", gr.update(choices=[], value=None)
                try:
                    resp = requests.post(
                        f"{get_api_base()}/Delete-Document",
                        json={"filename": filename},
                        timeout=30,
                    )
                except requests.RequestException as exc:
                    return f"Delete failed: API unavailable ({exc}).", gr.update(choices=fetch_uploads(), value=None)
                if resp.status_code != 200:
                    return f"Delete failed: {resp.text}", gr.update(choices=fetch_uploads(), value=None)
                # on success refresh uploads list
                files = fetch_uploads()
                return f"Deleted {filename}", gr.update(choices=files, value=None)

            upload_button.click(upload_and_refresh, inputs=file_input, outputs=[upload_output, uploads_dropdown])
            refresh_uploads_btn.click(lambda: gr.update(choices=fetch_uploads(), value=None), outputs=uploads_dropdown)
            delete_upload_btn.click(delete_upload, inputs=uploads_dropdown, outputs=[upload_output, uploads_dropdown])

        with gr.Tab("Ask Questions"):
            question_input = gr.Textbox(
                label="Your Question",
                placeholder="Ask a question about your uploaded documents...",
                lines=3,
            )
            ask_button = gr.Button("Ask Question", variant="primary")
            answer_output = gr.Markdown(label="Answer")
            agent_output = gr.Markdown(label="Agent Workflow Details")
            chat_display = gr.Chatbot(label="Conversation", type="messages")
            clear_history = gr.Button("Clear History")

            def ui_ask(question: str, chat: list[dict] | None):
                chat = chat or []
                answer, agent_details = ask_question(question)
                # append messages in Gradio's expected message format
                chat.append({"role": "user", "content": question})
                chat.append({"role": "assistant", "content": answer})
                return chat, answer, agent_details

            ask_button.click(ui_ask, inputs=[question_input, chat_display], outputs=[chat_display, answer_output, agent_output])
            clear_history.click(lambda: [], outputs=chat_display)

        with gr.Tab("Monitoring Dashboard"):
            refresh_button = gr.Button("Refresh Metrics")
            metrics_chart = gr.JSON(label="Application Monitoring Metrics")
            metrics_status = gr.Markdown(
                "### Monitoring Summary\nRefresh metrics after uploading or asking a question."
            )

            def refresh_metrics():
                chart_data = get_monitoring_chart()
                summary_text = (
                    f"### Monitoring Summary\n"
                    f"- Uploads: {chart_data.get('Uploads', 0)}\n"
                    f"- Questions: {chart_data.get('Questions', 0)}\n"
                    f"- Matches: {chart_data.get('Matches', 0)}\n"
                    f"- No Matches: {chart_data.get('No Matches', 0)}\n"
                )
                return chart_data, summary_text

            refresh_button.click(refresh_metrics, outputs=[metrics_chart, metrics_status])
            demo.load(refresh_metrics, outputs=[metrics_chart, metrics_status])
            # auto-refresh monitoring when uploads or questions are submitted
            upload_button.click(refresh_metrics, outputs=[metrics_chart, metrics_status])
            ask_button.click(refresh_metrics, outputs=[metrics_chart, metrics_status])
            # populate uploaded files list on startup
            demo.load(lambda: gr.update(choices=fetch_uploads(), value=None), outputs=uploads_dropdown)

    return demo


def launch_ui() -> None:
    """Launch Gradio UI."""
    # Keep UI fully local to avoid external asset/tunnel dependencies in restricted networks.
    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
    demo = build_ui()
    last_error = None
    for port in range(settings.gradio_port, settings.gradio_port + 6):
        try:
            demo.launch(
                server_name="0.0.0.0",
                server_port=port,
                share=False,
                ssr_mode=False,
                show_error=True,
            )
            return
        except OSError as exc:
            last_error = exc
            if port == settings.gradio_port + 5:
                raise
    if last_error is not None:
        raise last_error
