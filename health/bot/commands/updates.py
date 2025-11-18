import logging
from datetime import datetime

from bot import runtime
from bot.utils import split_message

logger = logging.getLogger(__name__)


async def updates_command(update, _context):
    """Provide short, verified health advisories from official sources."""
    user_id = update.effective_user.id
    logger.info("Updates command called by user %s", user_id)

    await update.message.chat.send_action(action="typing")
    today = datetime.now().strftime("%d %b %Y")

    updates_prompt = f"""You are a 2025 public-health assistant providing health alerts from official Indian sources.

Search for current government health updates in India (date: {today}) and provide health alerts in this EXACT format:

You're looking for health alerts. Here are some important ones:

COVID-19 Update
- [Current COVID-19 situation and guidance from MoHFW]

Dengue Fever
- [Current dengue situation and prevention guidance from IDSP]

Heatwave Alert
- [Current weather-related health guidance if applicable]

Mental Health Awareness
- [Current mental health resources and programs like NTMHP]

Mpox (Monkeypox) Alert
- [Current mpox situation and guidance if applicable]

[Add any other relevant health alerts with clear headings]

Stay informed and take care

Requirements:
- Use information from MoHFW, CoWIN, IDSP, and other official Indian health sources
- Keep each alert concise with practical guidance
- Include specific helplines or resources when available
- If no new updates for a category, provide general standing guidance
- Maximum 800 characters total
- No emojis, clear headings with capital letters"""

    try:
        response = runtime.text_model.generate_content(
            updates_prompt,
            generation_config={"temperature": 0.2, "max_output_tokens": 500},
        )
        updates_text = response.text.strip()

        for chunk in split_message(updates_text, 4000):
            await update.message.reply_text(chunk)
    except Exception as exc:
        logger.error("Error in updates_command: %s", exc, exc_info=True)
        await update.message.reply_text(
            "Sorry, I couldn't fetch the latest advisories right now. Please try /updates again in a moment."
        )


