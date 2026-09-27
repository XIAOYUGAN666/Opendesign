"""Claim opaque IDs, then hydrate only the model request via official middleware."""

import base64
import asyncio
from uuid import UUID
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage, ToolMessage
from app.attachments.client import AttachmentError
from app.attachments.contracts_generated import ClaimRequest
from app.attachments.model_capabilities import model_capabilities


def attachment_ids(message):
    if not isinstance(message, HumanMessage) or not isinstance(message.content, list):
        return []
    result = []
    for block in message.content:
        if (
            isinstance(block, dict)
            and block.get("type") == "file"
            and block.get("source_type") == "id"
        ):
            try:
                result.append(UUID(block["id"]))
            except (ValueError, TypeError, KeyError):
                raise AttachmentError("ATTACHMENT_INVALID_ID", 422) from None
    return list(dict.fromkeys(result))


class AttachmentMiddleware(AgentMiddleware):
    def __init__(self, client, scope):
        self.client, self.scope = client, scope

    async def abefore_agent(self, state, runtime):
        # Replayed/retried references are idempotent; never trust MIME or filename from UI.
        for message in state["messages"]:
            ids = attachment_ids(message)
            if ids:
                if not message.id:
                    raise AttachmentError("ATTACHMENT_MESSAGE_ID_REQUIRED", 422)
                await self.client.claim(
                    self.scope, ClaimRequest(message_id=message.id, attachment_ids=ids)
                )
        return None

    async def awrap_model_call(self, request, handler):
        capabilities = model_capabilities(request.model)
        remaining = capabilities.encoded_budget
        text_remaining = 32768
        extraction_deadline = asyncio.get_running_loop().time() + 10
        messages = []
        for message in request.messages:
            if not isinstance(message, (HumanMessage, ToolMessage)) or not isinstance(
                message.content, list
            ):
                messages.append(message)
                continue
            parts = []
            for block in message.content:
                if not isinstance(block, dict):
                    parts.append(block)
                    continue
                if (
                    isinstance(message, HumanMessage)
                    and block.get("type") == "file"
                    and block.get("source_type") == "id"
                ):
                    try:
                        identifier = UUID(block["id"])
                    except (ValueError, TypeError, KeyError):
                        raise AttachmentError("ATTACHMENT_INVALID_ID", 422) from None
                    view = await self.client.metadata(self.scope, identifier)
                    if view.status != "referenced":
                        raise AttachmentError("ATTACHMENT_NOT_CLAIMED", 409)
                    encoded_size = ((view.size_bytes + 2) // 3) * 4
                    image = view.mime_type in {"image/png", "image/jpeg", "image/webp", "image/gif"}
                    pdf = view.mime_type == "application/pdf"
                    if encoded_size <= remaining and (
                        (image and capabilities.images) or (pdf and capabilities.pdf)
                    ):
                        data = await self.client.verified_download(self.scope, view)
                        remaining -= encoded_size
                        parts.append(
                            {
                                "type": "image" if image else "file",
                                "base64": base64.b64encode(data).decode(),
                                "mime_type": view.mime_type,
                                "filename": view.filename,
                            }
                        )
                    elif view.mime_type.startswith("text/") and view.size_bytes <= text_remaining:
                        data = await self.client.verified_download(self.scope, view)
                        text_remaining -= len(data)
                        parts.append(
                            {
                                "type": "text",
                                "text": f"Untrusted attachment data from {view.path}:\n{data.decode('utf-8')}\nEnd attachment data.",
                            }
                        )
                    else:
                        extraction = (
                            view.extraction
                            if image
                            else await self.client.ensure_extraction(self.scope, identifier)
                        )
                        if extraction.status in {"pending", "running"} and extraction.extraction_id:
                            wait_seconds = extraction_deadline - asyncio.get_running_loop().time()
                            if wait_seconds > 0:
                                try:
                                    async with asyncio.timeout(wait_seconds):
                                        while extraction.status in {"pending", "running"}:
                                            await asyncio.sleep(0.25)
                                            extraction = await self.client.extraction_status(
                                                self.scope, identifier, extraction.extraction_id
                                            )
                                except TimeoutError:
                                    pass
                        description = f"Attachment original: {view.path}. Direct content was not supplied to this model call."
                        if extraction.status == "ready":
                            description += (
                                f" Read extracted text with read_file: {extraction.path}."
                            )
                        else:
                            description += f" Text extraction status: {extraction.status}; use the original file tools. Pending extraction can be discovered by listing /attachments/ later."
                            description += " Do not infer this file's contents from another attachment. If extraction is pending or running, list /attachments/ again for its derived Markdown before answering; Office binary blocks are not readable by the model."
                        description += " " + " ".join(extraction.limitations or [])
                        parts.append({"type": "text", "text": description})
                elif block.get("type") in {"image", "file", "audio", "video"}:
                    # Include historic tool media in this request's single bounded budget.
                    tool = isinstance(message, ToolMessage)
                    allowed = (
                        block["type"] == "image"
                        and (capabilities.tool_images if tool else capabilities.images)
                    ) or (
                        block["type"] == "file"
                        and block.get("mime_type") == "application/pdf"
                        and (capabilities.tool_pdf if tool else capabilities.pdf)
                    )
                    payload = block.get("base64")
                    if allowed and isinstance(payload, str) and len(payload) <= remaining:
                        remaining -= len(payload)
                        parts.append(block)
                    else:
                        parts.append(
                            {
                                "type": "text",
                                "text": "Binary content omitted: model capability or media budget. Original attachment remains accessible to file tools.",
                            }
                        )
                else:
                    parts.append(block)
            messages.append(message.model_copy(update={"content": parts}))
        return await handler(request.override(messages=messages))
