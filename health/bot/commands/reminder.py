import logging
from datetime import time, timezone
from typing import List
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from telegram import ReplyKeyboardMarkup, ReplyKeyboardRemove, Update
from telegram.ext import (
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from config import BOT_TIMEZONE
from bot.database import DatabaseManager

logger = logging.getLogger(__name__)

try:
    BOT_TZINFO = ZoneInfo(BOT_TIMEZONE)
except ZoneInfoNotFoundError:
    logger.warning(
        "Invalid BOT_TIMEZONE '%s'. Falling back to UTC for reminder scheduling.",
        BOT_TIMEZONE,
    )
    BOT_TZINFO = timezone.utc

ASKING_MED_NAME, ASKING_DOSAGE, ASKING_TIMING, ASKING_DURATION, WAITING_FOR_STOP_ID = range(5)

TIME_SLOTS = {
    "Morning (8 AM)": "08:00",
    "Afternoon (1 PM)": "13:00",
    "Evening (6 PM)": "18:00",
    "Night (10 PM)": "22:00",
    "Custom time": "custom",
}


def init_reminders_on_startup(application) -> None:
    """Load active reminders from the database and schedule them."""
    db = DatabaseManager()
    reminders = db.get_all_active_reminders()

    logger.info("Loading %d active reminders from database...", len(reminders))

    for reminder in reminders:
        try:
            schedule_reminder(application.job_queue, reminder["user_id"], reminder)
            logger.info("Scheduled reminder %s for user %s", reminder["id"], reminder["user_id"])
        except Exception as exc:
            logger.error("Failed to schedule reminder %s: %s", reminder["id"], exc)

    logger.info("All reminders loaded successfully")


async def start_reminder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start collecting reminder details."""
    context.user_data["reminder_setup"] = {}

    await update.message.reply_text(
        "💊 Medication Reminder Setup\n\n"
        "Let's set up a reminder for your medication.\n\n"
        "What is the name of the medication?\n"
        "(e.g., Amoxicillin, Paracetamol)"
    )

    return ASKING_MED_NAME


async def collect_med_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    med_name = update.message.text.strip()
    context.user_data["reminder_setup"]["med_name"] = med_name

    await update.message.reply_text(
        f"✅ Medicine: {med_name}\n\n"
        "What is the dosage?\n"
        "(e.g., 500mg, 1 tablet, 5ml)"
    )

    return ASKING_DOSAGE


async def collect_dosage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    dosage = update.message.text.strip()
    context.user_data["reminder_setup"]["dosage"] = dosage

    keyboard = [[slot] for slot in TIME_SLOTS.keys()]
    reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)

    await update.message.reply_text(
        f"✅ Dosage: {dosage}\n\n"
        "When should I remind you?\n"
        "Select a time slot:",
        reply_markup=reply_markup,
    )

    return ASKING_TIMING


async def collect_timing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    selected_slot = update.message.text.strip()

    if selected_slot == "Custom time":
        context.user_data["reminder_setup"]["custom_time"] = True
        await update.message.reply_text(
            "Please enter custom time in 24-hour format\n"
            "Example: 14:30 for 2:30 PM",
            reply_markup=ReplyKeyboardRemove(),
        )
        return ASKING_TIMING

    if context.user_data["reminder_setup"].get("custom_time"):
        try:
            hours, minutes = update.message.text.split(":")
            hours, minutes = int(hours), int(minutes)
            if not (0 <= hours <= 23 and 0 <= minutes <= 59):
                raise ValueError
            reminder_time = f"{hours:02d}:{minutes:02d}"
            context.user_data["reminder_setup"]["time"] = reminder_time
            context.user_data["reminder_setup"]["time_label"] = f"Custom ({reminder_time})"
            context.user_data["reminder_setup"].pop("custom_time", None)
        except Exception:
            await update.message.reply_text(
                "❌ Invalid time format. Please use HH:MM format\n"
                "Example: 14:30"
            )
            return ASKING_TIMING
    elif selected_slot in TIME_SLOTS:
        reminder_time = TIME_SLOTS[selected_slot]
        context.user_data["reminder_setup"]["time"] = reminder_time
        context.user_data["reminder_setup"]["time_label"] = selected_slot
    else:
        await update.message.reply_text("Please select a valid time slot")
        return ASKING_TIMING

    await update.message.reply_text(
        f"✅ Time: {context.user_data['reminder_setup']['time_label']}\n\n"
        "For how many days should I remind you?\n"
        "(Enter a number, e.g., 7 for one week, or 'ongoing' for indefinite)",
        reply_markup=ReplyKeyboardRemove(),
    )

    return ASKING_DURATION


async def collect_duration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    duration_text = update.message.text.strip().lower()

    if duration_text == "ongoing":
        duration_days = None
        duration_label = "Ongoing"
    else:
        try:
            duration_days = int(duration_text)
            duration_label = f"{duration_days} days"
        except ValueError:
            await update.message.reply_text("❌ Please enter a valid number or 'ongoing'")
            return ASKING_DURATION

    reminder_data = context.user_data["reminder_setup"]
    db = DatabaseManager()
    db.add_user(user_id, update.effective_user.username, update.effective_user.first_name)

    reminder_id = db.add_reminder(
        user_id=user_id,
        med_name=reminder_data["med_name"],
        dosage=reminder_data["dosage"],
        time_str=reminder_data["time"],
        time_label=reminder_data["time_label"],
        duration_days=duration_days,
        duration_label=duration_label,
    )

    reminder_data.update(
        {
            "id": reminder_id,
            "duration_days": duration_days,
            "duration_label": duration_label,
        }
    )

    schedule_reminder(context.job_queue, user_id, reminder_data)

    await update.message.reply_text(
        "✅ Reminder Set Successfully!\n\n"
        f"💊 Medicine: {reminder_data['med_name']}\n"
        f"💉 Dosage: {reminder_data['dosage']}\n"
        f"⏰ Time: {reminder_data['time_label']}\n"
        f"📅 Duration: {duration_label}\n"
        f"🆔 Reminder ID: #{reminder_id}\n\n"
        "I'll remind you daily at the specified time.\n\n"
        "Commands:\n"
        "/myreminders - View all reminders\n"
        "/stopreminder - Stop a reminder"
    )

    context.user_data.pop("reminder_setup", None)
    return ConversationHandler.END


def schedule_reminder(job_queue, user_id: int, reminder_data: dict) -> None:
    """Schedule a daily reminder job."""
    hours, minutes = map(int, reminder_data["time"].split(":"))
    reminder_time = time(hour=hours, minute=minutes, tzinfo=BOT_TZINFO)
    job_name = f"reminder_{user_id}_{reminder_data['id']}"

    job_queue.run_daily(
        send_reminder,
        time=reminder_time,
        days=(0, 1, 2, 3, 4, 5, 6),
        data={"user_id": user_id, "reminder": reminder_data},
        name=job_name,
    )

    logger.info("Scheduled reminder %s", job_name)


async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    """Send reminder notification to the user."""
    job = context.job
    user_id = job.data["user_id"]
    reminder = job.data["reminder"]

    message = (
        "⏰ Medication Reminder!\n\n"
        f"💊 {reminder['med_name']}\n"
        f"💉 Dosage: {reminder['dosage']}\n"
        "📋 Take your medication now!\n\n"
        f"🆔 Reminder ID: #{reminder['id']}"
    )

    try:
        await context.bot.send_message(chat_id=user_id, text=message)
        logger.info("Sent reminder %s to user %s", reminder["id"], user_id)
    except Exception as exc:
        logger.error("Failed to send reminder to user %s: %s", user_id, exc)


async def view_reminders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = DatabaseManager()
    reminders = db.get_user_reminders(update.effective_user.id)

    if not reminders:
        await update.message.reply_text(
            "📭 You don't have any active reminders.\n\n"
            "Use /reminder to set one!"
        )
        return

    message_lines: List[str] = ["📋 Your Active Reminders:\n"]
    for reminder in reminders:
        message_lines.append(
            "━━━━━━━━━━━━━━━━━━\n"
            f"🆔 #{reminder['id']}\n"
            f"💊 {reminder['med_name']}\n"
            f"💉 {reminder['dosage']}\n"
            f"⏰ {reminder['time_label']}\n"
            f"📅 {reminder['duration_label'] or 'Not set'}\n"
        )

    message_lines.append("━━━━━━━━━━━━━━━━━━\nUse /stopreminder to stop a reminder")
    await update.message.reply_text("".join(message_lines))


async def stop_reminder_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = DatabaseManager()
    reminders = db.get_user_reminders(update.effective_user.id)

    if not reminders:
        await update.message.reply_text("📭 You don't have any active reminders to stop.")
        return ConversationHandler.END

    message_lines = ["Which reminder would you like to stop?\n\n"]
    for reminder in reminders:
        message_lines.append(
            f"🆔 #{reminder['id']}: {reminder['med_name']} at {reminder['time_label']}\n"
        )
    message_lines.append("\nReply with the reminder ID number (e.g., 1)")

    await update.message.reply_text("".join(message_lines))
    return WAITING_FOR_STOP_ID


async def stop_reminder_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = DatabaseManager()
    user_id = update.effective_user.id

    try:
        reminder_id = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("❌ Please enter a valid reminder ID number")
        return WAITING_FOR_STOP_ID

    reminders = db.get_user_reminders(user_id)
    reminder_to_remove = next((r for r in reminders if r["id"] == reminder_id), None)

    if not reminder_to_remove:
        await update.message.reply_text("❌ Reminder ID not found")
        return WAITING_FOR_STOP_ID

    db.deactivate_reminder(reminder_id)
    job_name = f"reminder_{user_id}_{reminder_id}"
    for job in context.job_queue.get_jobs_by_name(job_name):
        job.schedule_removal()

    await update.message.reply_text(
        "✅ Reminder stopped!\n\n"
        f"💊 {reminder_to_remove['med_name']}\n"
        f"⏰ {reminder_to_remove['time_label']}\n\n"
        "The reminder has been deleted."
    )

    return ConversationHandler.END


async def cancel_reminder_setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("reminder_setup", None)
    await update.message.reply_text(
        "❌ Reminder setup cancelled.\n\n"
        "Use /reminder to start again.",
        reply_markup=ReplyKeyboardRemove(),
    )
    return ConversationHandler.END


def get_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[CommandHandler("reminder", start_reminder)],
        states={
            ASKING_MED_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_med_name)],
            ASKING_DOSAGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_dosage)],
            ASKING_TIMING: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_timing)],
            ASKING_DURATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_duration)],
        },
        fallbacks=[CommandHandler("cancel", cancel_reminder_setup)],
        name="reminder_setup",
        persistent=False,
    )


def get_additional_handlers():
    return [
        CommandHandler("myreminders", view_reminders),
        ConversationHandler(
            entry_points=[CommandHandler("stopreminder", stop_reminder_start)],
            states={
                WAITING_FOR_STOP_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, stop_reminder_confirm)],
            },
            fallbacks=[CommandHandler("cancel", cancel_reminder_setup)],
            name="stop_reminder",
            persistent=False,
        ),
    ]


