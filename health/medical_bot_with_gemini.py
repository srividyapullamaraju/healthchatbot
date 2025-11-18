import os
from telegram import Update, ReplyKeyboardRemove, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler, CallbackQueryHandler
import google.generativeai as genai
import json
import logging

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ====== ADD YOUR API KEYS HERE ======
TELEGRAM_BOT_TOKEN = "8278025927:AAEvKuqB6I-5htxxnyn0k93GEvRUjp74kRQ"
GEMINI_API_KEY = "AIzaSyAQInYwi9JTBtR0YEFY7B-BkGqek1Wl-Jk"  # Get from https://makersuite.google.com/app/apikey

# Configure Gemini
genai.configure(api_key=GEMINI_API_KEY)
# Using Flash model - much higher rate limits (15 requests/min vs 2/min for Pro)
model = genai.GenerativeModel('models/gemini-2.5-flash-exp')

# Conversation states
ASKING_SYMPTOMS, ASKING_FOLLOWUP = range(2)

# Store user consultation data
user_consultations = {}
doctor_summary_data = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command - begin consultation"""
    logger.info(f"User {update.effective_user.id} started consultation")
    user_id = update.effective_user.id
    
    # Clear any previous summary data
    doctor_summary_data.pop(user_id, None)
    
    # Initialize user consultation
    user_consultations[user_id] = {
        "symptoms": [],
        "answers": [],
        "question_count": 0,
        "conversation": ""
    }
    
    await update.message.reply_text(
        "🏥 Medical Symptom Checker\n\n"
        "I'll ask you questions about your symptoms to help identify possible conditions.\n\n"
        "⚠ DISCLAIMER: This is NOT a substitute for professional medical advice. "
        "Always consult a healthcare provider for proper diagnosis and treatment.\n\n"
        "Please describe your main symptom or health concern:"
    )
    
    return ASKING_SYMPTOMS

async def collect_initial_symptom(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Collect the initial symptom and start asking follow-up questions"""
    user_id = update.effective_user.id
    initial_symptom = update.message.text
    
    logger.info(f"User {user_id} initial symptom: {initial_symptom}")
    
    # Store initial symptom
    user_consultations[user_id]["symptoms"].append(initial_symptom)
    user_consultations[user_id]["conversation"] = f"Patient's initial complaint: {initial_symptom}\n\n"
    
    await update.message.chat.send_action(action="typing")
    
    # Get first follow-up question
    try:
        question = await get_next_question(user_id)
        
        if question is None:
            logger.info(f"User {user_id} - Ready for diagnosis after first symptom")
            return await provide_diagnosis(update, context, user_id)
        
        # Store the question
        user_consultations[user_id]["current_question"] = question
        user_consultations[user_id]["question_count"] += 1
        
        logger.info(f"User {user_id} - Asking question {user_consultations[user_id]['question_count']}: {question}")
        
        await update.message.reply_text(
            f"📋 Question {user_consultations[user_id]['question_count']}:\n\n{question}"
        )
        
        return ASKING_FOLLOWUP
        
    except Exception as e:
        logger.error(f"Error in collect_initial_symptom: {str(e)}", exc_info=True)
        await update.message.reply_text(f"Sorry, an error occurred: {str(e)}\n\nPlease try /start again.")
        return ConversationHandler.END

async def collect_followup_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Collect answers to follow-up questions"""
    user_id = update.effective_user.id
    answer = update.message.text
    
    logger.info(f"User {user_id} answered: {answer}")
    
    # Store answer
    current_q = user_consultations[user_id]["current_question"]
    user_consultations[user_id]["answers"].append({"question": current_q, "answer": answer})
    user_consultations[user_id]["conversation"] += f"Q: {current_q}\nA: {answer}\n\n"
    
    await update.message.chat.send_action(action="typing")
    
    try:
        # Get next question or diagnosis
        question = await get_next_question(user_id)
        
        if question is None:
            logger.info(f"User {user_id} - Ready for diagnosis")
            return await provide_diagnosis(update, context, user_id)
        
        # Ask next question
        user_consultations[user_id]["current_question"] = question
        user_consultations[user_id]["question_count"] += 1
        
        logger.info(f"User {user_id} - Asking question {user_consultations[user_id]['question_count']}: {question}")
        
        await update.message.reply_text(
            f"📋 Question {user_consultations[user_id]['question_count']}:\n\n{question}"
        )
        
        return ASKING_FOLLOWUP
        
    except Exception as e:
        logger.error(f"Error in collect_followup_answer: {str(e)}", exc_info=True)
        await update.message.reply_text(f"Sorry, an error occurred: {str(e)}\n\nPlease try /start again.")
        return ConversationHandler.END

async def get_next_question(user_id):
    """Use Gemini to determine the next question or if ready for diagnosis"""
    consultation = user_consultations[user_id]
    
    prompt = f"""You are a medical AI conducting a symptom assessment. Based on the conversation below, decide what to ask next.

CONVERSATION SO FAR:
{consultation['conversation']}

NUMBER OF QUESTIONS ASKED: {consultation['question_count']}

INSTRUCTIONS:
- If you've asked 5-7 questions and have enough info for assessment, respond with: READY_FOR_DIAGNOSIS
- Otherwise, respond with ONLY your next question (one clear, specific question)
- Ask about: duration, severity, location, associated symptoms, triggers, medical history
- Keep questions simple and easy to answer
- Focus on the most relevant medical information needed

Your response (either "READY_FOR_DIAGNOSIS" or a single question):"""

    logger.info(f"Sending prompt to Gemini for user {user_id}")
    
    response = model.generate_content(prompt)
    response_text = response.text.strip()
    
    logger.info(f"Gemini response for user {user_id}: {response_text}")
    
    if "READY_FOR_DIAGNOSIS" in response_text:
        return None
    
    return response_text

async def provide_diagnosis(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id):
    """Provide final assessment based on all collected information"""
    logger.info(f"Providing diagnosis for user {user_id}")
    consultation = user_consultations[user_id]
    
    diagnosis_prompt = f"""Based on this medical consultation, provide a comprehensive assessment:

{consultation['conversation']}

Provide your assessment with these sections:

🔍 POSSIBLE CONDITIONS:
List 2-3 most likely conditions in order of probability, with brief descriptions

💡 REASONING:
Explain your assessment based on the symptoms provided

⚠ SEVERITY:
Rate as: URGENT / MODERATE / MILD and explain why

👨‍⚕ RECOMMENDATIONS:
What should the patient do next? (self-care, when to see doctor, etc.)

🚨 WARNING SIGNS:
Symptoms requiring immediate medical attention

🏠 SELF-CARE:
Safe home remedies if applicable

Keep it clear, concise, and professional. Emphasize this is NOT a definitive diagnosis.
Use evidence-based medical information and be conservative in recommendations."""

    await update.message.chat.send_action(action="typing")
    
    try:
        response = model.generate_content(diagnosis_prompt)
        diagnosis = response.text
        
        logger.info(f"Diagnosis generated for user {user_id}")
        
        # Split long messages if needed
        chunks = split_message(diagnosis, 4000)
        
        await update.message.reply_text("✅ Assessment Complete\n\nHere's my analysis based on your symptoms:")
        
        for chunk in chunks:
            await update.message.reply_text(chunk)
        
        await update.message.reply_text(
            "\n━━━━━━━━━━━━━━━━━━\n"
            "⚕ Remember: This is an AI assessment tool, not a replacement for professional medical advice. "
            "Please consult with a qualified healthcare provider for proper diagnosis and treatment.\n\n"
            "Type /start to begin a new consultation."
        )
        
        # Store data for doctor summary feature
        doctor_summary_data[user_id] = {
            "conversation": consultation['conversation'],
            "symptoms": consultation['symptoms'][:],
            "answers": consultation['answers'][:],
            "assessment": diagnosis
        }
        
        # Offer doctor consultation summary
        consult_keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("👨‍⚕️ Consult Doctor", callback_data="consult_doctor")]
        ])
        
        await update.message.reply_text(
            "Need to brief a doctor quickly? Tap below and I'll create a concise summary of your symptoms and findings.",
            reply_markup=consult_keyboard
        )
        
        # Clear consultation data
        del user_consultations[user_id]
        logger.info(f"Consultation completed for user {user_id}")
        
    except Exception as e:
        logger.error(f"Error in provide_diagnosis: {str(e)}", exc_info=True)
        await update.message.reply_text(f"Sorry, an error occurred while generating diagnosis: {str(e)}")
    
    return ConversationHandler.END

def split_message(text, max_length=4000):
    """Split long messages into chunks"""
    if len(text) <= max_length:
        return [text]
    
    chunks = []
    while text:
        if len(text) <= max_length:
            chunks.append(text)
            break
        
        split_pos = text.rfind('\n', 0, max_length)
        if split_pos == -1:
            split_pos = text.rfind(' ', 0, max_length)
        if split_pos == -1:
            split_pos = max_length
        
        chunks.append(text[:split_pos])
        text = text[split_pos:].lstrip()
    
    return chunks

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel current consultation"""
    user_id = update.effective_user.id
    logger.info(f"User {user_id} cancelled consultation")
    
    if user_id in user_consultations:
        del user_consultations[user_id]
    
    await update.message.reply_text(
        "Consultation cancelled. Type /start to begin a new one.",
        reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log errors"""
    logger.error(f"Update {update} caused error {context.error}", exc_info=context.error)

async def handle_consult_doctor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Generate doctor-ready summary when user taps Consult Doctor"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    summary_data = doctor_summary_data.get(user_id)
    
    if not summary_data:
        await query.edit_message_text(
            "⚠️ I couldn't find a recent consultation. Please run /start to begin a new assessment."
        )
        return
    
    await query.edit_message_text("🩺 Preparing a doctor-ready summary...")
    
    # Build prompt for Gemini
    answers_text = "\n".join(
        [f"Q: {entry['question']}\nA: {entry['answer']}" for entry in summary_data.get("answers", [])]
    )
    
    summary_prompt = f"""You are a clinical assistant preparing a concise note for a physician.
Summarize the patient's information using the sections below. Use bullet points and clinical tone.

PATIENT SYMPTOMS:
{', '.join(summary_data.get('symptoms', []))}

DETAILED CONVERSATION:
{summary_data.get('conversation', '')}

AI ASSESSMENT:
{summary_data.get('assessment', '')}

QUESTION AND ANSWER PAIRS:
{answers_text}

FORMAT:
👤 Patient Snapshot
🩺 Key Symptoms & Timeline
📋 Pertinent Positives
🚫 Pertinent Negatives / What patient denied
⚠️ Red Flags / Urgent Concerns
🧪 Suggested Tests or Vitals to Review
📝 Suggested Next Steps for Physician

Keep it under 1800 characters, use bullet points, and avoid giving definitive diagnoses. Highlight information that saves the doctor time."""
    
    try:
        response = model.generate_content(summary_prompt)
        doctor_summary = response.text.strip()
        
        chunks = split_message(doctor_summary, 4000)
        for chunk in chunks:
            await context.bot.send_message(
                chat_id=user_id,
                text=chunk
            )
        
        await context.bot.send_message(
            chat_id=user_id,
            text="✅ Summary ready! Share this with your doctor so they can review your case faster.\nType /start to begin a new consultation anytime."
        )
        
    except Exception as e:
        logger.error(f"Error generating doctor summary: {str(e)}", exc_info=True)
        await context.bot.send_message(
            chat_id=user_id,
            text=f"Sorry, I couldn't create the doctor summary right now: {str(e)}"
        )

def main():
    """Start the bot"""
    logger.info("Starting Medical Symptom Checker Bot...")
    
    # Check if Gemini API key is set
    if GEMINI_API_KEY == "YOUR_GEMINI_API_KEY_HERE":
        logger.error("Please set your Gemini API key in the GEMINI_API_KEY variable")
        print("❌ Error: Please set your Gemini API key")
        print("📖 See get_gemini_key.md for instructions")
        return
    
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Conversation handler for symptom checking
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            ASKING_SYMPTOMS: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_initial_symptom)],
            ASKING_FOLLOWUP: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_followup_answer)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    
    application.add_handler(conv_handler)
    application.add_handler(CallbackQueryHandler(handle_consult_doctor, pattern="^consult_doctor$"))
    application.add_error_handler(error_handler)
    
    logger.info("🏥 Medical Symptom Checker Bot is running and ready!")
    print("🏥 Medical Symptom Checker Bot is running...")
    print("🤖 AI-powered symptom analysis with Gemini")
    print("📱 Send /start to your bot to begin!")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
