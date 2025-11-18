import logging

from bot.state import diet_profiles, users_waiting_for_diet_info
from bot.utils import split_message
from bot import runtime

logger = logging.getLogger(__name__)


async def diet_command(update, _context):
    """Entry point for personalized diet planning."""
    user_id = update.effective_user.id
    users_waiting_for_diet_info.add(user_id)

    await update.message.reply_text(
        "**Personalized Diet Planner**\n\n"
        "Tell me a bit about you in **one message**:\n"
        "• Goal: weight loss / gain / diabetes / PCOS / thyroid / high‑protein\n"
        "• Age & gender\n"
        "• Height & weight (if you know them)\n"
        "• Activity: sedentary / moderate / active\n"
        "• Food style: veg / non‑veg / vegan\n"
        "• Any health issues or allergies\n\n"
        "Example:\n"
        "\"Weight loss, 28F, 160cm, 75kg, sedentary, vegetarian, early diabetes, no milk.\""
    )


async def handle_diet_info(update, _context):
    """Generate a personalized diet plan based on user description."""
    user_id = update.effective_user.id
    user_input = update.message.text or ""

    users_waiting_for_diet_info.discard(user_id)
    diet_profiles[user_id] = user_input

    await update.message.chat.send_action(action="typing")

    diet_prompt = f"""You are a 2025 clinical diet assistant creating a personalized daily diet plan.
User info: {user_input}

Create a complete 1-day diet plan that MUST include ALL of these sections in this exact order:

Morning reset:
- Warm lemon water in the morning (mandatory)
- Optional: soaked nuts/seed mix

Breakfast ideas:
- Option 1: Oats with fruits OR vegetable idlis with sambar (specify portion)
- Option 2: Alternative healthy breakfast option (specify portion)

Mid-morning:
- One seasonal fruit (e.g., apple) OR coconut water

Lunch plate:
- Two multigrain rotis (or brown rice equivalent)
- Dal (protein)
- Vegetable sabji
- Salad
- Curd

Evening bites:
- Light snacks: roasted chana OR sprouts (specify portion)

Dinner (light):
- Vegetable soup OR salad OR khichdi with curd (specify portion)
- Reminder: walk after dinner

Hydration & habits:
- Stay hydrated throughout the day (specify litres)
- Avoid sugar and fried foods
- Control portions
- Walk after dinner

Allowed foods:
- Fruits
- Vegetables
- Whole grains
- Dal
- Curd
- Nuts
(List 5-6 items tailored to their profile)

Avoid / limit:
- Sugar
- White rice
- Maida items
- Junk foods
(List 4-5 specific items relevant to their goal)

Extra tips:
- 2 concise lines reinforcing their main goal (weight loss/gain/diabetes/PCOS/thyroid/high-protein)

Keep it simple, practical, and everyday-friendly. Use plain bullets, no emojis, no complex recipes. Total length should be under 1000 characters."""

    try:
        response = runtime.text_model.generate_content(diet_prompt)
        plan = response.text.strip()

        for chunk in split_message(plan, 4000):
            await update.message.reply_text(chunk)

        await update.message.reply_text(
            "ℹ️ This is a general diet example. Always adapt based on your doctor's or dietitian's advice.\n\n"
            "For water or meal reminders, you can use `/remind`.\n"
            "To ask about a specific food (e.g., rice, coffee), use `/food Rice for weight loss`."
        )
    except Exception as exc:
        logger.error("Error in handle_diet_info: %s", exc, exc_info=True)
        await update.message.reply_text(
            "Sorry, I couldn't generate a diet plan right now. Please try again in a moment."
        )


