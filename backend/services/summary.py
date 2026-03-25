import httpx
import logging
from core.config import settings

logger = logging.getLogger(__name__)


async def generate_title_and_summary(text: str) -> dict:
    """
    Send text to OpenThaiGPT to generate a title and summary.
    Uses httpx.AsyncClient (NOT openai SDK).
    Returns {"title": str, "summary": str}.
    """
    # Truncate input text to ~3000 chars to stay within token limits
    text_sample = text[:3000] if len(text) > 3000 else text

    prompt = (
        "จากข้อความต่อไปนี้ ให้สร้าง:\n"
        "1. ชื่อเรื่อง (title) สั้นๆ ไม่เกิน 100 ตัวอักษร\n"
        "2. สรุปเนื้อหา (summary) ไม่เกิน 500 ตัวอักษร\n\n"
        "ตอบในรูปแบบ:\n"
        "TITLE: [ชื่อเรื่อง]\n"
        "SUMMARY: [สรุป]\n\n"
        f"ข้อความ:\n{text_sample}"
    )

    payload = {
        "model": "/model",
        "messages": [
            {"role": "system", "content": "คุณเป็นผู้ช่วยวิจัยที่เชี่ยวชาญในการสรุปเอกสาร"},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 500,
        "temperature": 0.3,
        "stream": False,
    }

    headers = {
        "Content-Type": "application/json",
        "apikey": settings.OPENTHAIGPT_API_KEY,
    }

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            settings.OPENTHAIGPT_URL,
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
        data = response.json()

    content = data["choices"][0]["message"]["content"]

    # Parse TITLE: and SUMMARY: from response
    title = ""
    summary = ""
    for line in content.split("\n"):
        line = line.strip()
        if line.startswith("TITLE:"):
            title = line[6:].strip()
        elif line.startswith("SUMMARY:"):
            summary = line[8:].strip()

    # Fallback if parsing fails
    if not title:
        title = text_sample[:50].strip() + "..."
    if not summary:
        summary = text_sample[:500].strip()

    return {"title": title, "summary": summary}
