import logging
import re

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from bot.state import completed_diagnoses, users_waiting_for_vaccine_info
from bot.utils import split_message
from bot import runtime

logger = logging.getLogger(__name__)


async def vaccine_command(update, _context):
    """Provide vaccination schedules - can be used without consultation."""
    user_id = update.effective_user.id
    logger.info("Vaccine command called by user %s", user_id)

    await update.message.chat.send_action(action="typing")

    if user_id in completed_diagnoses:
        consultation_text = completed_diagnoses[user_id]
        vaccine_prompt = f"""Completed consultation:
{consultation_text}

Use verified 2025 vaccination schedules (WHO/CDC/national health ministry) to list ONLY upcoming doses. Keep it concise (<900 characters).

FORMAT:

💉 **Upcoming Vaccines (2025)**
• [Vaccine 1] – [When due] – [Why it's needed]
• [Vaccine 2] – [When due] – [Why it's needed]
• [Vaccine 3] – [When due] – [Why it's needed]

If exact 2025 data is unavailable, clearly say so and guide the user to official health portals.

⚠️ **Reminder**
• General guidance only. Confirm with your doctor or government schedule."""

        try:
            response = runtime.text_model.generate_content(vaccine_prompt)
            vaccine_info = response.text

            logger.info("Vaccine information provided for user %s", user_id)

            chunks = split_message(vaccine_info, 4000)

            await update.message.reply_text("💉 Vaccination Schedule Information\n\nHere's your personalized vaccine information:")
            for chunk in chunks:
                await update.message.reply_text(chunk)

            reminder_keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Set Vaccine Reminder", callback_data="vaccine_reminder")]
            ])
            await update.message.reply_text(
                "📅 Want reminder nudges before a dose? Tap below to set it up.",
                reply_markup=reminder_keyboard
            )

            await update.message.reply_text(
                "\n━━━━━━━━━━━━━━━━━━\n"
                "💡 Remember: Vaccination schedules may vary. Always consult healthcare providers and official health authorities for the most current information.\n\n"
                "🏥 **Other Features Available:**\n"
                "• /diet - Personalized diet plans\n"
                "• /food - Ask about specific foods\n"
                "• /encyclopedia - Quick health encyclopedia\n"
                "• /pharmacy - Find pharmacies & compare prices\n"
                "• /emergency - Quick emergency help\n"
                "• /updates - Official health advisories\n"
                "• /hospital - Find nearby hospitals\n"
                "• /vaccine - Get vaccination schedules\n"
                "• /remind - Set medicine reminders\n"
                "• /tips - Get helpful tips\n"
                "• /medicines - Get medicine information\n"
                "• /report - Analyze medical reports\n"
                "• /medicine_scanner - Scan medicine strips\n"
                "• /prescription - Scan doctor prescriptions\n"
                "• /start - Start a new consultation\n"
                "• /cancel - End current consultation\n\n"
                "Would you like help with anything else? 💙"
            )

        except Exception as exc:
            logger.error("Error in vaccine_command: %s", exc, exc_info=True)
            await update.message.reply_text(f"Sorry, I couldn't generate vaccine information right now: {exc}")
    else:
        users_waiting_for_vaccine_info.add(user_id)
        await update.message.reply_text(
            "💉 **Vaccine Helper**\n\n"
            "Send me three things so I can pull the 2025 schedule for you:\n"
            "• Age\n"
            "• Gender\n"
            "• City/Country\n\n"
            "Example: \"25, female, Bengaluru\"\n\n"
            "I'll reply with upcoming doses based on official 2025 guidelines."
        )


async def handle_vaccine_info(update, _context):
    """Handle user input for vaccine information."""
    user_id = update.effective_user.id
    user_input = update.message.text or ""

    users_waiting_for_vaccine_info.discard(user_id)

    logger.info("Handling vaccine info from user %s: %s...", user_id, user_input[:50])
    logger.debug("Full user input for vaccine info: %s", user_input)

    await update.message.chat.send_action(action="typing")

    # Extract basic info from user input
    age = None
    age_match = re.search(r'(\d+)\s*(years? old|year old|yrs? old|yr old)', user_input.lower())
    if age_match:
        age = age_match.group(1)

    gender = None
    text_lower = user_input.lower()
    if re.search(r'\bfemale\b', text_lower):
        gender = "female"
    elif re.search(r'\bmale\b', text_lower):
        gender = "male"
    elif re.search(r'\bother\b', text_lower):
        gender = "other"

    location = None
    location_patterns = [
        r'living in\s+([^,.!?]+)',
        r'from\s+([^,.!?]+)',
        r'in\s+([^,.!?]+)\s*(?:city|state|country)?',
        r'at\s+([^,.!?]+)'
    ]
    for pattern in location_patterns:
        match = re.search(pattern, user_input.lower())
        if match:
            location = match.group(1).strip()
            break

    mock_consultation = (
        f"User Information:\nAge: {age or 'Not specified'}\n"
        f"Gender: {gender or 'Not specified'}\n"
        f"Location: {location or 'Not specified'}\n\n"
        f"User message: {user_input}"
    )

    vaccine_prompt = f"""User details:
{mock_consultation}

Use official 2025 vaccination schedules (WHO/CDC/national health ministry) to list ONLY upcoming doses. Keep it under 900 characters.

FORMAT:

💉 **Upcoming Vaccines (2025)**
• [Vaccine 1] – [When due] – [Why it matters]
• [Vaccine 2] – [When due] – [Why it matters]
• [Vaccine 3] – [When due] – [Why it matters]

If you lack 2025 data for this region, say so and suggest official portals.

⚠️ **Reminder**
• General guidance only. Confirm with your doctor or government schedule."""

    try:
        response = runtime.text_model.generate_content(vaccine_prompt)
        vaccine_info = response.text

        logger.info("Vaccine information provided for user %s (direct input)", user_id)

        chunks = split_message(vaccine_info, 4000)

        await update.message.reply_text("💉 Vaccination Schedule Information\n\nHere's your personalized vaccine information:")
        for chunk in chunks:
            await update.message.reply_text(chunk)

        reminder_keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("Set Vaccine Reminder", callback_data="vaccine_reminder")]
        ])
        await update.message.reply_text(
            "📅 Want me to remind you before a dose is due? Tap below to set it up.",
            reply_markup=reminder_keyboard
        )

        await update.message.reply_text(
            "\n━━━━━━━━━━━━━━━━━━\n"
            "💡 Remember: Vaccination schedules may vary. Always consult healthcare providers and official health authorities for the most current information.\n\n"
            "🏥 **Other Features Available:**\n"
            "• /diet - Personalized diet plans\n"
            "• /food - Ask about specific foods\n"
            "• /encyclopedia - Quick health encyclopedia\n"
            "• /pharmacy - Find pharmacies & compare prices\n"
            "• /emergency - Quick emergency help\n"
            "• /updates - Official health advisories\n"
            "• /hospital - Find nearby hospitals\n"
            "• /vaccine - Get vaccination schedules\n"
            "• /remind - Set medicine reminders\n"
            "• /tips - Get helpful tips\n"
            "• /medicines - Get medicine information\n"
            "• /report - Analyze medical reports\n"
            "• /medicine_scanner - Scan medicine strips\n"
            "• /prescription - Scan doctor prescriptions\n"
            "• /start - Start a new consultation\n"
            "• /cancel - End current consultation\n\n"
            "Would you like help with anything else? 💙"
        )

    except Exception as exc:
        logger.error("Error in handle_vaccine_info: %s", exc, exc_info=True)
        await update.message.reply_text(f"Sorry, I couldn't generate vaccine information right now: {exc}")


