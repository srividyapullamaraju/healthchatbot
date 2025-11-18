import os
import sys
import psutil
from telegram import Update, ReplyKeyboardRemove, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler, CallbackQueryHandler
import google.generativeai as genai
import json
import logging
from PIL import Image
import io
import requests
import googlemaps
from datetime import datetime, timedelta
import re
from langdetect import detect
from deep_translator import GoogleTranslator

from bot import runtime
from bot.state import (
    completed_diagnoses,
    users_waiting_for_diet_info,
    users_waiting_for_vaccine_info,
)
from bot.utils import split_message
from bot.commands.diet import diet_command, handle_diet_info
from bot.commands.vaccine import vaccine_command, handle_vaccine_info
from bot.commands.updates import updates_command
from bot.commands import reminder as reminder_commands

# Get reminder handlers from the reminder module
reminder_conv_handler = reminder_commands.get_handler()
extra_reminder_handlers = reminder_commands.get_additional_handlers()

try:
    from pdf2image import convert_from_bytes
    PDF_TO_IMAGE_AVAILABLE = True
except Exception:
    PDF_TO_IMAGE_AVAILABLE = False

# Check if another instance is already running
PID_FILE = "medical_bot.pid"

# Multi-language support
translator = GoogleTranslator(source='auto', target='en')

# Language-specific messages
MESSAGES = {
    'en': {
        'welcome': "🏥 Medical Symptom Checker\n\nI'll ask you questions about your symptoms to help identify possible conditions.\n\nCommands:\n/start - Begin consultation\n/tips - Get tips only (after diagnosis)\n/medicines - Get medicine information (after diagnosis)\n/diet - Personalized diet plans\n/food - Ask about specific foods\n/encyclopedia - Quick health encyclopedia\n/hospital - Find nearby hospitals\n/vaccine - Get vaccination information\n/report - Analyze medical reports (blood tests, x-rays)\n/medicine_scanner - Scan medicine strips for detailed info\n/prescription - Scan doctor prescriptions\n/reminder - Set medicine reminders\n/emergency - Quick emergency help\n/updates - Official health advisories\n/cancel - End consultation",
        'start_consultation': "Please complete your current consultation first with /start, then you can ask for tips!\n\nOr if you want to end this consultation, use /cancel",
        'no_diagnosis': "I don't have any recent diagnosis to provide tips for. Please start a new consultation with /start first!",
        'vaccine_prompt': "**Vaccine Helper**\n\nTell me:\n• Your age\n• Your gender\n• Your city/country\n\nExample:\n\"25, female, Bengaluru\"\n\nI'll reply with a short list of upcoming vaccines.",
        'hospital_prompt': "**Hospital Finder**\n\nShare your GPS location or type your area/city.\n\nExample:\n\"Kukatpally, Hyderabad\"\n\nI'll send a list of nearby hospitals with distance.",
        'reminder_prompt': "**Medicine Reminder Setup**\n\nPlease tell me:\n• Medicine name\n• When to take (e.g., \"8 AM daily\")\n• How many days\n\nExample: \"Paracetamol at 8 AM for 3 days\"",
        'cancel': "Consultation cancelled. Start a new one anytime with /start!",
        'error': "Sorry, I couldn't process that. Please try again."
    },
    'hi': {
        'welcome': "मेडिकल लक्षण जांचकर्ता\n\nमैं आपके लक्षणों के बारे में प्रश्न पूछकर संभावित स्थितियों की पहचान करने में मदद करूंगा।\n\nकमांड:\n/start - परामर्श शुरू करें\n/tips - केवल टिप्स प्राप्त करें (निदान के बाद)\n/medicines - दवा की जानकारी प्राप्त करें (निदान के बाद)\n/hospital - नजदीकी अस्पताल खोजें\n/vaccine - टीकाकरण जानकारी प्राप्त करें\n/report - मेडिकल रिपोर्ट विश्लेषण करें (ब्लड टेस्ट, एक्स-रे)\n/medicine_scanner - दवा स्ट्रिप स्कैन करें\n/prescription - डॉक्टर की पर्ची स्कैन करें\n/reminder - दवा रिमाइंडर सेट करें\n/emergency - त्वरित आपातकालीन मदद\n/updates - सरकारी स्वास्थ्य परामर्श\n/cancel - परामर्श रद्द करें",
        'start_consultation': "कृपया पहले /start से अपना वर्तमान परामर्श पूरा करें, फिर आप टिप्स के लिए पूछ सकते हैं!\n\nया यदि आप इस परामर्श को समाप्त करना चाहते हैं, तो /cancel का उपयोग करें",
        'no_diagnosis': "मेरे पास टिप्स प्रदान करने के लिए कोई हालिया निदान नहीं है। कृपया पहले /start के साथ एक नया परामर्श शुरू करें!",
        'vaccine_prompt': "**टीका सहायक**\n\nकृपया बताएँ:\n• आपकी उम्र\n• आपका लिंग\n• आपका शहर/देश\n\nउदाहरण:\n\"25, महिला, बेंगलुरु\"\n\nमैं आसान भाषा में आने वाले टीकों की छोटी सूची दूँगा।",
        'hospital_prompt': "**अस्पताल खोजक**\n\nअपना GPS लोकेशन शेयर करें या अपना क्षेत्र/शहर लिखें।\n\nउदाहरण:\n\"कुकटपल्ली, हैदराबाद\"\n\nमैं नज़दीकी अस्पतालों की सरल सूची दिखाऊँगा।",
        'reminder_prompt': "**दवा अनुस्मारक सेटअप**\n\nकृपया मुझे बताएं:\n• दवा का नाम\n• कब लेना है (जैसे, \"दैनिक सुबह 8 बजे\")\n• कितने दिन\n\nउदाहरण: \"पैरासिटामोल सुबह 8 बजे 3 दिनों के लिए\"",
        'cancel': "परामर्श रद्द कर दिया गया। किसी भी समय /start के साथ नया शुरू करें!",
        'error': "क्षमा करें, मैं इसे प्रोसेस नहीं कर सका। कृपया फिर से कोशिश करें।"
    },
    'es': {
        'welcome': "Verificador de Síntomas Médicos\n\nTe haré preguntas sobre tus síntomas para ayudar a identificar posibles condiciones.\n\nComandos:\n/start - Comenzar consulta\n/tips - Obtener consejos solo (después del diagnóstico)\n/medicines - Obtener información de medicamentos (después del diagnóstico)\n/hospital - Encontrar hospitales cercanos\n/vaccine - Obtener información de vacunación\n/report - Analizar informes médicos (análisis de sangre, radiografías)\n/medicine_scanner - Escanear medicamentos\n/prescription - Escanear recetas médicas\n/reminder - Configurar recordatorios de medicamentos\n/emergency - Ayuda de emergencia\n/updates - Actualizaciones sanitarias oficiales\n/cancel - Cancelar consulta",
        'start_consultation': "Por favor completa tu consulta actual con /start, ¡luego puedes pedir consejos!\n\nO si quieres terminar esta consulta, usa /cancel",
        'no_diagnosis': "No tengo ningún diagnóstico reciente para proporcionar consejos. ¡Por favor comienza una nueva consulta con /start primero!",
        'vaccine_prompt': "**Ayuda de Vacunas**\n\nDime:\n• Tu edad\n• Tu género\n• Tu ciudad/país\n\nEjemplo:\n\"25, mujer, Bengaluru\"\n\nTe daré una lista corta y clara de dosis próximas.",
        'hospital_prompt': "**Buscador de Hospitales**\n\nComparte tu ubicación GPS o escribe tu zona/ciudad.\n\nEjemplo:\n\"Kukatpally, Hyderabad\"\n\nTe mostraré una lista breve de hospitales cercanos con la distancia.",
        'reminder_prompt': "**Configuración de Recordatorio de Medicamentos**\n\nPor favor dime:\n• Nombre del medicamento\n• Cuándo tomarlo (ej., \"8 AM diariamente\")\n• Cuántos días\n\nEjemplo: \"Paracetamol a las 8 AM por 3 días\"",
        'cancel': "Consulta cancelada. ¡Comienza una nueva en cualquier momento con /start!",
        'error': "Lo siento, no pude procesar eso. Por favor intenta de nuevo."
    },
    'fr': {
        'welcome': "Vérificateur de Symptômes Médicaux\n\nJe vous poserai des questions sur vos symptômes pour aider à identifier les conditions possibles.\n\nCommandes:\n/start - Commencer la consultation\n/tips - Obtenir des conseils seulement (après le diagnostic)\n/medicines - Obtenir des informations sur les médicaments (après le diagnostic)\n/hospital - Trouver des hôpitaux à proximité\n/vaccine - Obtenir des informations sur la vaccination\n/report - Analyser les rapports médicaux (analyses sanguines, radiographies)\n/medicine_scanner - Scanner les médicaments\n/prescription - Scanner les ordonnances\n/reminder - Configurer des rappels de médicaments\n/emergency - Aide d'urgence rapide\n/updates - Mises à jour sanitaires officielles\n/cancel - Annuler la consultation",
        'start_consultation': "Veuillez compléter votre consultation actuelle avec /start, puis vous pouvez demander des conseils!\n\nOu si vous voulez mettre fin à cette consultation, utilisez /cancel",
        'no_diagnosis': "Je n'ai aucun diagnostic récent pour fournir des conseils. Veuillez commencer une nouvelle consultation avec /start d'abord!",
        'vaccine_prompt': "**Aide Vaccins**\n\nIndiquez-moi:\n• Votre âge\n• Votre genre\n• Votre ville/pays\n\nExemple :\n\"25 ans, femme, Bengaluru\"\n\nJe répondrai avec une petite liste de prochaines doses, facile à lire.",
        'hospital_prompt': "**Chercheur d'Hôpitaux**\n\nPartagez votre position GPS ou écrivez votre quartier/ville.\n\nExemple :\n\"Kukatpally, Hyderabad\"\n\nJe vous enverrai une courte liste d'hôpitaux proches avec la distance.",
        'reminder_prompt': "**Configuration de Rappel de Médicaments**\n\nVeuillez me dire:\n• Nom du médicament\n• Quand le prendre (ex., \"8 AM quotidiennement\")\n• Combien de jours\n\nExemple: \"Paracétamol à 8 AM pendant 3 jours\"",
        'cancel': "Consultation annulée. Commencez une nouvelle à tout moment avec /start!",
        'error': "Désolé, je n'ai pas pu traiter cela. Veuillez réessayer."
    },
    'te': {
        'welcome': "మెడికల్ లక్షణ పరిశీలకుడు\n\nనేను మీ లక్షణాల గురించి ప్రశ్నలు అడిగి సంభావ్య పరిస్థితులను గుర్తించడంలో సహాయం చేస్తాను.\n\nఆదేశాలు:\n/start - సంప్రదింపులు ప్రారంభించండి\n/tips - చిట్కాలు మాత్రమే పొందండి (రోగనిర్ధారణ తర్వాత)\n/medicines - మందుల సమాచారం పొందండి (రోగనిర్ధారణ తర్వాత)\n/diet - వ్యక్తిగత ఆహార ప్రణాళికలు\n/food - నిర్దిష్ట ఆహారాల గురించి అడగండి\n/encyclopedia - శీఘ్ర ఆరోగ్య విజ్ఞాన సర్వస్వం\n/hospital - సమీపంలోని ఆసుపత్రులను కనుగొనండి\n/vaccine - టీకారణ సమాచారం పొందండి\n/report - మెడికల్ నివేదికలను విశ్లేషించండి (రక్త పరీక్షలు, ఎక్స్-రే)\n/medicine_scanner - వివరాల కోసం మందుల స్ట్రిప్‌లను స్కాన్ చేయండి\n/prescription - వైద్యుల ప్రిస్క్రిప్షన్‌లను స్కాన్ చేయండి\n/reminder - మందుల రిమైండర్‌లను సెట్ చేయండి\n/emergency - తక్షణ అత్యవసర సహాయం\n/updates - ప్రభుత్వ ఆరోగ్య నవీకరణలు\n/cancel - సంప్రదింపులను ముగించండి",
        'start_consultation': "దయచేసి మీ ప్రస్తుత సంప్రదింపులను /startతో పూర్తి చేయండి, ఆపై మీరు చిట్కాలు కోరవచ్చు!\n\nలేదా మీరు ఈ సంప్రదింపులను ముగించాలనుకుంటే, /cancel ఉపయోగించండి",
        'no_diagnosis': "నా వద్ద చిట్కాలు అందించడానికి ఇటీవలి రోగనిర్ధారణ లేదు. దయచేసి ముందుగా /startతో కొత్త సంప్రదింపులు ప్రారంభించండి!",
        'vaccine_prompt': "**టీకా సహాయకుడు**\n\nదయచేసి చెప్పండి:\n• మీ వయస్సు\n• మీ లింగం\n• మీ నగరం/దేశం\n\nఉదాహరణ:\n\"25, female, Bengaluru\"\n\nసులభంగా చదవగల చిన్న టీకా లిస్ట్ పంపుతాను.",
        'hospital_prompt': "**ఆసుపత్రి వెతకడం**\n\nమీ GPS లొకేషన్ లేదా మీ ఏరియా/నగరం టైప్ చేయండి.\n\nఉదాహరణ:\n\"కుకట్‌పల్లి, హైదరాబాద్\"\n\nదగ్గరి ఆసుపత్రుల చిన్న లిస్ట్ చూపిస్తాను.",
        'reminder_prompt': "**మందుల రిమైండర్ సెటప్**\n\nదయచేసి నాకు చెప్పండి:\n• మందు పేరు\n• ఎప్పుడు తీసుకోవాలి (ఉదా., \"రోజూ ఉదయం 8 గంటలకు\")\n• ఎంత రోజులు\n\nఉదాహరణ: \"పారాసెటమాల్ ఉదయం 8 గంటలకు 3 రోజులు\"",
        'cancel': "సంప్రదింపులు రద్దు చేయబడ్డాయి. ఎప్పుడైనా /startతో కొత్తవి ప్రారంభించండి!",
        'error': "క్షమించండి, నేను దానిని ప్రాసెస్ చేయలేకపోయాను. దయచేసి మళ్లీ ప్రయత్నించండి."
    }
}

def detect_language(text):
    """Detect the language of the user's message"""
    try:
        lang = detect(text)
        # Return supported languages, default to English if not supported
        if lang in MESSAGES:
            return lang
        return 'en'
    except:
        return 'en'

def get_message(key, lang='en'):
    """Get message in the specified language"""
    return MESSAGES.get(lang, MESSAGES['en']).get(key, MESSAGES['en'].get(key, ''))

def translate_text(text, target_lang='en'):
    """Translate text to the target language"""
    try:
        if target_lang == 'en':
            return text  # No translation needed for English
        translated = GoogleTranslator(source='auto', target=target_lang).translate(text)
        return translated.text
    except:
        return text  # Return original text if translation fails

# Health data tracking
health_data = {}  # Store user health data
HEALTH_TRACKING_COMMANDS = ['bp', 'sugar', 'sleep', 'weight', 'period']

# Prescription-based medication schedules (from /prescription)
prescription_schedules = {}  # user_id -> list of meds with timing info

# Simple in-memory adherence log (per user)
adherence_log = {}  # user_id -> list of {"timestamp": datetime, "medicine": str, "status": "taken"|"missed"}

# Emergency mode tracking
emergency_users = set()  # user_ids currently in emergency mode
users_waiting_for_emergency_issue = set()

EMERGENCY_ISSUE_KEYWORDS = {
    "pain", "bleed", "bleeding", "burn", "injury", "injured", "fracture",
    "fall", "accident", "unconscious", "seizure", "attack", "allergy",
    "allergic", "sting", "bite", "poison", "choking", "breath", "breathing",
    "stroke", "heart", "cardiac", "dizzy", "dizziness", "faint", "fever",
    "vomit", "vomiting", "diabetes", "sugar", "low", "high", "shock",
    "wound", "cut", "sprain", "spasm", "labor", "labour", "delivery",
    "poisoning"
}

# Optional offline cache for medical encyclopedia
try:
    with open("health_encyclopedia_cache.json", "r", encoding="utf-8") as f:
        HEALTH_WIKI_CACHE = json.load(f)
except Exception:
    HEALTH_WIKI_CACHE = {}

def get_health_message(key, lang='en'):
    """Get health tracking messages in the specified language"""
    health_messages = {
        'en': {
            'tracking_menu': "**Health Data Tracking**\n\nTrack:\n• Blood Pressure (BP)\n• Blood Sugar\n• Sleep\n• Weight\n• Menstrual Cycle\n\nChoose what to track or type the value directly:\n\nExample formats:\n• BP: \"120/80\" or \"bp 120/80\"\n• Sugar: \"95 mg/dL\" or \"sugar 95\"\n• Sleep: \"7.5 hours\" or \"sleep 7.5\"\n• Weight: \"70 kg\" or \"weight 70\"\n• Period: \"period started\" or \"period day 1\"\n\nType /track [value] to record data",
            'bp_recorded': "**Blood Pressure Recorded**\n{data}\n\n{insights}",
            'sugar_recorded': "**Blood Sugar Recorded**\n{data}\n\n{insights}",
            'sleep_recorded': "**Sleep Recorded**\n{data}\n\n{insights}",
            'weight_recorded': "**Weight Recorded**\n{data}\n\n{insights}",
            'period_recorded': "**Menstrual Cycle Recorded**\n{data}\n\n{insights}",
            'trends': "**Your Health Trends**\n{trends_data}",
            'no_data': "No health data recorded yet. Start tracking with /track command!"
        },
        'hi': {
            'tracking_menu': "**हेल्थ डेटा ट्रैकिंग**\n\nट्रैक करें:\n• ब्लड प्रेशर (BP)\n• ब्लड शुगर\n• नींद\n• वजन\n• मासिक चक्र\n\nचुनें कि क्या ट्रैक करना है या सीधे मान टाइप करें:\n\nउदाहरण प्रारूप:\n• BP: \"120/80\" या \"bp 120/80\"\n• शुगर: \"95 mg/dL\" या \"sugar 95\"\n• नींद: \"7.5 घंटे\" या \"sleep 7.5\"\n• वजन: \"70 किग्रा\" या \"weight 70\"\n• पीरियड: \"period started\" या \"period day 1\"\n\nडेटा रिकॉर्ड करने के लिए /track [value] टाइप करें",
            'bp_recorded': "**BP रिकॉर्डेड**\n{data}\n\n{insights}",
            'sugar_recorded': "**शुगर रिकॉर्डेड**\n{data}\n\n{insights}",
            'sleep_recorded': "**नींद रिकॉर्डेड**\n{data}\n\n{insights}",
            'weight_recorded': "**वजन रिकॉर्डेड**\n{data}\n\n{insights}",
            'period_recorded': "**पीरियड रिकॉर्डेड**\n{data}\n\n{insights}",
            'trends': "**आपके हेल्थ ट्रेंड्स**\n{trends_data}",
            'no_data': "अभी तक कोई हेल्थ डेटा रिकॉर्ड नहीं हुआ। /track कमांड से ट्रैकिंग शुरू करें!"
        },
        'es': {
            'tracking_menu': "**Seguimiento de Datos de Salud**\n\nSeguir:\n• Presión Arterial (BP)\n• Azúcar\n• Sueño\n• Peso\n• Ciclo menstrual\n\nElija qué seguir o escriba el valor directamente:\n\nFormatos de ejemplo:\n• BP: \"120/80\" o \"bp 120/80\"\n• Azúcar: \"95 mg/dL\" o \"sugar 95\"\n• Sueño: \"7.5 horas\" o \"sleep 7.5\"\n• Peso: \"70 kg\" o \"weight 70\"\n• Período: \"period started\" o \"period day 1\"\n\nEscriba /track [value] para registrar datos",
            'bp_recorded': "**BP Registrado**\n{data}\n\n{insights}",
            'sugar_recorded': "**Azúcar Registrado**\n{data}\n\n{insights}",
            'sleep_recorded': "**Sueño Registrado**\n{data}\n\n{insights}",
            'weight_recorded': "**Peso Registrado**\n{data}\n\n{insights}",
            'period_recorded': "**Período Registrado**\n{data}\n\n{insights}",
            'trends': "**Tus Tendencias de Salud**\n{trends_data}",
            'no_data': "Sin datos de salud registrados aún. ¡Comienza a seguir con el comando /track!"
        },
        'fr': {
            'tracking_menu': "**Suivi des Données de Santé**\n\nSuivre:\n• Pression Artérielle (BP)\n• Sucre\n• Sommeil\n• Poids\n• Cycle menstruel\n\nChoisissez quoi suivre ou tapez directement la valeur:\n\nFormats d'exemple:\n• BP: \"120/80\" ou \"bp 120/80\"\n• Sucre: \"95 mg/dL\" ou \"sugar 95\"\n• Sommeil: \"7.5 heures\" ou \"sleep 7.5\"\n• Poids: \"70 kg\" ou \"weight 70\"\n• Période: \"period started\" ou \"period day 1\"\n\nTapez /track [value] pour enregistrer les données",
            'bp_recorded': "**BP Enregistré**\n{data}\n\n{insights}",
            'sugar_recorded': "**Sucre Enregistré**\n{data}\n\n{insights}",
            'sleep_recorded': "**Sommeil Enregistré**\n{data}\n\n{insights}",
            'weight_recorded': "**Poids Enregistré**\n{data}\n\n{insights}",
            'period_recorded': "**Période Enregistrée**\n{data}\n\n{insights}",
            'trends': "**Vos Tendances de Santé**\n{trends_data}",
            'no_data': "Aucune donnée de santé enregistrée encore. Commencez à suivre avec la commande /track!"
        },
        'te': {
            'tracking_menu': "**ఆరోగ్య డేటా ట్రాకింగ్**\n\nట్రాక్ చేయండి:\n• రక్తపోతు (BP)\n• షుగర్\n• నిద్ర\n• బరువు\n• మాసిక చక్రం\n\nట్రాక్ చేయాలనుకున్నది ఎంచుకోండి లేదా నేరుగా విలువ టైప్ చేయండి:\n\nఉదాహరణ ఫార్మాట్లు:\n• BP: \"120/80\" లేదా \"bp 120/80\"\n• షుగర్: \"95 mg/dL\" లేదా \"sugar 95\"\n• నిద్ర: \"7.5 గంటలు\" లేదా \"sleep 7.5\"\n• బరువు: \"70 కిగ్రా\" లేదా \"weight 70\"\n• పీరియడ్: \"period started\" లేదా \"period day 1\"\n\nడేటా రికార్డ్ చేయడానికి /track [value] టైప్ చేయండి",
            'bp_recorded': "**BP రికార్డ్ చేయబడింది**\n{data}\n\n{insights}",
            'sugar_recorded': "**షుగర్ రికార్డ్ చేయబడింది**\n{data}\n\n{insights}",
            'sleep_recorded': "**నిద్ర రికార్డ్ చేయబడింది**\n{data}\n\n{insights}",
            'weight_recorded': "**బరువు రికార్డ్ చేయబడింది**\n{data}\n\n{insights}",
            'period_recorded': "**పీరియడ్ రికార్డ్ చేయబడింది**\n{data}\n\n{insights}",
            'trends': "**మీ ఆరోగ్య ధోరణులు**\n{trends_data}",
            'no_data': "ఇంకా ఆరోగ్య డేటా రికార్డ్ చేయబడలేదు. /track కమాండ్తో ట్రాకింగ్ ప్రారంభించండి!"
        }
    }
    return health_messages.get(lang, health_messages['en']).get(key, '')

def get_report_message(key, lang='en'):
    """Get report analysis messages in the specified language"""
    report_messages = {
        'en': {
            'report_instructions': "**Medical Report Analysis**\n\nI can analyze your medical reports!\n\n**How to use:**\n1. Take a photo of your report from your phone\n2. Send the photo in this chat\n3. I'll analyze it and explain in simple terms\n\n**Supported reports:**\n• Blood test reports\n• X-ray reports\n• Lab results\n• Medical documents\n\n**What I provide:**\n• Simple explanations\n• Highlight abnormal values\n• Normal ranges\n• Next step recommendations\n\n**Disclaimer**: This is AI analysis. Please consult your doctor!",
            'analysis_header': "**Medical Report Analysis**",
            'analyzing': "Analyzing your report...",
            'error': "Sorry, I couldn't analyze the report. Please try again.",
            'disclaimer': "**Important**: This is AI analysis. It doesn't replace medical advice. Please consult your doctor!"
        },
        'hi': {
            'report_instructions': "**मेडिकल रिपोर्ट विश्लेषण**\n\nमैं आपकी मेडिकल रिपोर्ट का विश्लेषण कर सकता हूं!\n\n**उपयोग कैसे करें:**\n1. अपने फोन से रिपोर्ट की फोटो लें\n2. इस चैट में फोटो भेजें\n3. मैं इसका विश्लेषण करूंगा और सरल शब्दों में समझाऊंगा\n\n**समर्थित रिपोर्ट:**\n• ब्लड टेस्ट रिपोर्ट\n• एक्स-रे रिपोर्ट\n• लैब परिणाम\n• मेडिकल दस्तावेज\n\n**मैं क्या प्रदान करता हूं:**\n• सरल व्याख्याएं\n• असामान्य मान हाइलाइट\n• सामान्य रेंज\n• अगले कदम की सिफारिशें\n\n**चेतावनी**: यह AI विश्लेषण है। कृपया अपने डॉक्टर से संपर्क करें!",
            'analysis_header': "**मेडिकल रिपोर्ट विश्लेषण**",
            'analyzing': "आपकी रिपोर्ट का विश्लेषण कर रहा हूं...",
            'error': "क्षमा करें, मैं रिपोर्ट का विश्लेषण नहीं कर सका। कृपया फिर से कोशिश करें।",
            'disclaimer': "**महत्वपूर्ण**: यह AI विश्लेषण है। यह मेडिकल सलाह की जगह नहीं लेता। कृपया अपने डॉक्टर से संपर्क करें!"
        },
        'es': {
            'report_instructions': "**Análisis de Informes Médicos**\n\n¡Puedo analizar sus informes médicos!\n\n**Cómo usar:**\n1. Tome una foto de su informe desde su teléfono\n2. Envíe la foto en este chat\n3. La analizaré y explicaré en términos simples\n\n**Informes compatibles:**\n• Informes de análisis de sangre\n• Informes de rayos X\n• Resultados de laboratorio\n• Documentos médicos\n\n**Lo que proporciono:**\n• Explicaciones simples\n• Valores anormales destacados\n• Rangos normales\n• Recomendaciones de próximos pasos\n\n**Aviso**: Este es un análisis de IA. ¡Por favor consulte a su médico!",
            'analysis_header': "**Análisis de Informe Médico**",
            'analyzing': "Analizando su informe...",
            'error': "Lo siento, no pude analizar el informe. Por favor intente de nuevo.",
            'disclaimer': "**Importante**: Este es un análisis de IA. No reemplaza el consejo médico. ¡Por favor consulte a su médico!"
        },
        'fr': {
            'report_instructions': "**Analyse de Rapports Médicaux**\n\nJe peux analyser vos rapports médicaux!\n\n**Comment utiliser:**\n1. Prenez une photo de votre rapport depuis votre téléphone\n2. Envoyez la photo dans ce chat\n3. Je l'analyserai et l'expliquerai en termes simples\n\n**Rapports compatibles:**\n• Rapports d'analyse sanguine\n• Rapports de rayons X\n• Résultats de laboratoire\n• Documents médicaux\n\n**Ce que je fournis:**\n• Explications simples\n• Valeurs anormales mises en évidence\n• Plages normales\n• Recommandations d'étapes suivantes\n\n**Avertissement**: Ceci est une analyse IA. Veuillez consulter votre médecin!",
            'analysis_header': "**Analyse de Rapport Médical**",
            'analyzing': "Analyse de votre rapport...",
            'error': "Désolé, je n'ai pas pu analyser le rapport. Veuillez réessayer.",
            'disclaimer': "**Important**: Ceci est une analyse IA. Elle ne remplace pas l'avis médical. Veuillez consulter votre médecin!"
        },
        'te': {
            'report_instructions': "**మెడికల్ నివేదికల విశ్లేషణ**\n\nనేను మీ మెడికల్ నివేదికలను విశ్లేషించగలను!\n\n**ఎలా ఉపయోగించాలి:**\n1. మీ ఫోన్ నుండి మీ నివేదిక ఫోటో తీసుకోండి\n2. ఈ చాట్‌లో ఫోటోను పంపండి\n3. నేను దానిని విశ్లేషించి సాధారణ పదాలలో వివరిస్తాను\n\n**మద్దతు ఉన్న నివేదికలు:**\n• రక్త పరీక్ష నివేదికలు\n• ఎక్స్-రే నివేదికలు\n• ల్యాబ్ ఫలితాలు\n• మెడికల్ డాక్యుమెంట్లు\n\n**నేను అందిస్తాను:**\n• సాధారణ వివరణలు\n• అసాధారణ విలువలను హైలైట్ చేయడం\n• సాధారణ పరిధులు\n• తదుపరి దశల సిఫార్సులు\n\n**హెచ్చరిక**: ఇది AI విశ్లేషణ. దయచేసి మీ వైద్యుడిని సంప్రదించండి!",
            'analysis_header': "**మెడికల్ నివేదిక విశ్లేషణ**",
            'analyzing': "మీ నివేదికను విశ్లేషిస్తోంది...",
            'error': "క్షమించండి, నేను నివేదికను విశ్లేషించలేకపోయాను. దయచేసి మళ్లీ ప్రయత్నించండి.",
            'disclaimer': "**ముఖ్యమైనది**: ఇది AI విశ్లేషణ. ఇది వైద్య సలహాను భర్తీ చేయదు. దయచేసి మీ వైద్యుడిని సంప్రదించండి!"
        }
    }
    return report_messages.get(lang, report_messages['en']).get(key, '')
    
    # BP patterns
    if 'bp' in text or '/' in text:
        bp_match = re.search(r'(\d+)\s*/\s*(\d+)', text)
        if bp_match:
            return 'bp', f"{bp_match.group(1)}/{bp_match.group(2)}"
    
    # Sugar patterns
    if 'sugar' in text or 'glucose' in text or 'mg/dl' in text:
        sugar_match = re.search(r'(\d+)', text)
        if sugar_match:
            return 'sugar', f"{sugar_match.group(1)} mg/dL"
    
    # Sleep patterns
    if 'sleep' in text or 'hour' in text:
        sleep_match = re.search(r'(\d+\.?\d*)', text)
        if sleep_match:
            return 'sleep', f"{sleep_match.group(1)} hours"
    
    # Weight patterns
    if 'weight' in text or 'kg' in text or 'lbs' in text:
        weight_match = re.search(r'(\d+\.?\d*)', text)
        if weight_match:
            return 'weight', f"{weight_match.group(1)} kg"
    
    # Period patterns
    if 'period' in text:
        if 'started' in text or 'start' in text:
            return 'period', 'Day 1 - Started'
        elif 'day' in text:
            day_match = re.search(r'day\s*(\d+)', text)
            if day_match:
                return 'period', f"Day {day_match.group(1)}"
    
    return None, None

async def track_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle health tracking command"""
    user_id = update.effective_user.id
    user_input = ' '.join(context.args) if context.args else update.message.text
    
    # Detect language
    lang = detect_language(user_input)
    
    # Initialize user data if not exists
    if user_id not in health_data:
        health_data[user_id] = {
            'bp': [],
            'sugar': [],
            'sleep': [],
            'weight': [],
            'period': []
        }
    
    # Parse input
    data_type, value = parse_health_input(user_input)
    
    if not data_type:
        # Show tracking menu
        await update.message.reply_text(
            get_health_message('tracking_menu', lang)
        )
        return
    
    # Record data
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    health_data[user_id][data_type].append({
        'value': value,
        'timestamp': timestamp
    })
    
    # Generate insights using Gemini
    insights_prompt = f"""Based on this health data entry, provide brief insights and recommendations:

Health Data Type: {data_type}
Value: {value}
Date: {timestamp}

Provide insights in this format:
📊 **Analysis**: [Brief analysis of the value]
💡 **Recommendation**: [1-2 line recommendation]
⚠️ **Alert**: [If concerning, otherwise say "Normal range"]

Keep it concise and actionable."""

    try:
        response = model.generate_content(insights_prompt)
        insights = response.text
    except:
        insights = "Data recorded successfully. Continue tracking for better insights."
    
    # Send confirmation with insights
    message_key = f'{data_type}_recorded'
    await update.message.reply_text(
        get_health_message(message_key, lang).format(
            data=f"📅 {timestamp}\n📊 {value}",
            insights=insights
        )
    )

async def trends_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show health trends"""
    user_id = update.effective_user.id
    user_input = update.message.text
    lang = detect_language(user_input)
    
    if user_id not in health_data or not any(health_data[user_id].values()):
        await update.message.reply_text(
            get_health_message('no_data', lang)
        )
        return
    
    trends_data = "📈 **Recent Entries:**\n\n"
    
    for metric, entries in health_data[user_id].items():
        if entries:
            latest = entries[-1]
            trends_data += f"🔸 {metric.title()}: {latest['value']} ({latest['timestamp']})\n"
    
    # Generate trend analysis
    trends_prompt = f"""Analyze these health trends and provide insights:

{trends_data}

Provide analysis in this format:
📊 **Overall Trend**: [Brief analysis]
🎯 **Goal**: [Recommendations for improvement]
⚠️ **Watch**: [Anything to monitor]

Keep it encouraging and actionable."""
    
    try:
        response = model.generate_content(trends_prompt)
        analysis = response.text
        await update.message.reply_text(
            get_health_message('trends', lang).format(
                trends_data=analysis
            )
        )
    except:
        await update.message.reply_text(trends_data)

async def analyze_medical_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Analyze medical reports (blood tests, x-rays) from uploaded images"""
    user_id = update.effective_user.id
    user_input = update.message.text if update.message.text else ""
    lang = detect_language(user_input)
    
    # Clear the user state after processing
    user_states[user_id] = None
    
    # Get the photo
    photo_file = await update.message.photo[-1].get_file()
    
    # Download image
    image_data = io.BytesIO()
    await photo_file.download_to_memory(image_data)
    image_data.seek(0)
    
    # Convert to PIL Image
    image = Image.open(image_data)
    
    await update.message.chat.send_action(action="typing")
    
    # Create concise, user-friendly prompt for medical report analysis
    report_prompt = f"""You are scanning a medical report image for a non-medical user.
Your goal: be SHORT, CLEAR and REASSURING. Avoid long paragraphs.

TASK:
- Find only the most important risky values (high/low/abnormal)
- Explain them in very simple words
- Tell the user what to do next

FORMAT EXACTLY AS BELOW (USE BULLET POINTS • AND KEEP UNDER 900 CHARACTERS):

📋 **Simple Report Summary**
• [1 short sentence about overall result]

🚨 **Values in Danger**
• [Test]: [Value] (Normal: [range]) → [Why this matters in 1 short line]
• [Test]: [Value] (Normal: [range]) → [When it becomes serious]

💡 **What This Means for You**
• [Very simple explanation point 1]
• [Very simple explanation point 2]

🏥 **What You Should Do Now**
• [When to consult a doctor]
• [If any value is very high/critical, say to see a doctor urgently]

⚠️ **Important Reminder**
• This is not a diagnosis. Always follow your doctor's advice."""

    try:
        # Prepare image for Gemini
        image_data.seek(0)
        image_bytes = image_data.getvalue()
        
        response = model.generate_content([report_prompt, Image.open(io.BytesIO(image_bytes))])
        analysis = response.text
        
        logger.info(f"Medical report analyzed for user {user_id}")
        
        # Split long messages if needed
        chunks = split_message(analysis, 4000)
        
        await update.message.reply_text("� **Enhanced Report Analysis**\n\n📊 Analyzing with advanced risk detection...")
        
        for chunk in chunks:
            await update.message.reply_text(chunk)
        
        await update.message.reply_text(
            "⚠️ This isn’t a diagnosis. If I marked any value as high/critical, book a doctor visit soon.\n"
            "Need another scan? Use /report again."
        )
        
    except Exception as e:
        logger.error(f"Error analyzing medical report: {str(e)}", exc_info=True)
        await update.message.reply_text(
            f"Sorry, I couldn't analyze the report right now: {str(e)}\n\n"
            "Please ensure the image is clear and try again."
        )

async def medicine_scanner_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle medicine scanner command with creative interface"""
    user_id = update.effective_user.id
    user_input = update.message.text
    lang = detect_language(user_input)
    
    # Create streamlined inline keyboard for medicine scanner
    keyboard = [
        [InlineKeyboardButton("Scan Medicine Strip", callback_data="scan_medicine")],
        [
            InlineKeyboardButton("Search by Name", callback_data="search_medicine_name"),
            InlineKeyboardButton("Injection Info", callback_data="injection_info")
        ]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "**Medicine Scanner**\n"
        "Snap a strip or pack, and I'll pull the key info in plain language.\n\n"
        "Pick what you need:",
        reply_markup=reply_markup
    )

async def info_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show information about the bot and available commands"""
    info_text = """🏥 *Medical Symptom Checker Bot*

*Available Commands:*

🔍 *Diagnosis & Analysis*
• `/start` - Start symptom diagnosis consultation
• `/scan` - Quick image scan for health analysis
• `/encyclopedia` - Search medical encyclopedia
• `/tips` - Get health tips based on previous diagnosis

📋 *Prescriptions & Reports*
• `/prescription` - Analyze prescription
• `/report` - Analyze medical reports
• `/medicine_scanner` - Scan medicine packaging

🏪 *Services*
• `/pharmacy` - Find nearby pharmacies & compare prices
• `/hospital` - Find nearby hospitals
• `/emergency` - Emergency services

💊 *Health Management*
• `/diet` - Get personalized diet plans
• `/food` - Check food information
• `/vaccine` - Vaccine information
• `/updates` - Health updates & alerts

💊 *Medicine Reminders*
• `/setreminder` - Set medicine reminder
• `/taken` - Mark medicine as taken
• `/missed` - Mark medicine as missed
• `/adherence` - View adherence report

❓ *Help*
• `/info` - Show this information
• `/cancel` - Cancel current operation

*Features:*
✅ Multi-language support (English, Hindi, Spanish, French, Telugu)
✅ AI-powered symptom analysis
✅ Image analysis for medical reports & prescriptions
✅ Location-based hospital/pharmacy finder
✅ Personalized diet planning
✅ Medicine price comparison
✅ Health tracking & reminders

⚠️ *Disclaimer:* This bot provides information for educational purposes only and is not a substitute for professional medical advice."""
    
    await update.message.reply_text(info_text, parse_mode="Markdown")


async def scan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Quick image scan command for disease analysis"""
    user_id = update.effective_user.id
    user_input = update.message.text
    lang = detect_language(user_input)
    
    # Set user state to expect an image for analysis
    user_states[user_id] = 'scan'
    
    messages = get_messages(lang)
    
    await update.message.reply_text(
        "🔍 **Quick Health Scan**\n\n"
        "Send me a photo of:\n"
        "• Skin condition, rash, or injury\n"
        "• Visible symptoms\n"
        "• Medical concern you want checked\n\n"
        "I'll analyze it and tell you what it might be and what to do next.\n\n"
        "⚠️ This is AI analysis, not a medical diagnosis.",
        reply_markup=ReplyKeyboardRemove()
    )

async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_input = update.message.text
    lang = detect_language(user_input)
    
    # Create inline keyboard for file upload options
    keyboard = [
        [
            InlineKeyboardButton("Upload Photo", callback_data="upload_photo"),
            InlineKeyboardButton("Upload Document", callback_data="upload_document")
        ],
        [
            InlineKeyboardButton("Blood Test", callback_data="report_type_blood"),
            InlineKeyboardButton("X-Ray", callback_data="report_type_xray")
        ],
        [
            InlineKeyboardButton("Lab Results", callback_data="report_type_lab"),
            InlineKeyboardButton("Prescription", callback_data="report_type_prescription")
        ],
        [
            InlineKeyboardButton("Help", callback_data="report_help"),
            InlineKeyboardButton("Cancel", callback_data="report_cancel")
        ]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "**Report Scanner**\n"
        "Upload a lab photo, and I'll highlight the risky numbers in plain English.\n\n"
        "Choose how you'd like to send it:",
        reply_markup=reply_markup
    )

async def prescription_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Guide users to upload prescriptions for structured extraction"""
    user_id = update.effective_user.id
    user_states[user_id] = 'prescription'
    
    await update.message.reply_text(
        "**Prescription Scanner**\n"
        "Send a clear photo or PDF of your doctor's prescription and I'll pull out:\n"
        "• Patient & doctor details\n"
        "• Medicine names, dose, frequency\n"
        "• Duration & special instructions\n\n"
        "Tips:\n"
        "• Use bright light, avoid glare\n"
        "• Make sure the handwriting is readable\n"
        "• PDFs work best if text is typed or clearly scanned"
    )

async def handle_medicine_scanner_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback queries from medicine scanner options"""
    query = update.callback_query
    await query.answer()
    
    callback_data = query.data
    user_id = update.effective_user.id
    
    if callback_data == "scan_medicine":
        # Set user state to expect a medicine photo
        user_states[user_id] = 'medicine'
        
        await query.edit_message_text(
            "**Ready for your photo!**\n"
            "• Show the medicine name clearly\n"
            "• Use bright light & steady hands\n"
            "• Send the picture right here\n\n"
            "I'll read it and reply with the essentials."
        )
        
    elif callback_data == "search_medicine_name":
        await query.edit_message_text(
            "**Search by name**\n"
            "Just type the medicine (e.g., “Paracetamol 500mg”) and I'll send quick facts."
        )
        
    elif callback_data == "injection_info":
        # Set user state to expect a medicine photo
        user_states[user_id] = 'medicine'
        
        await query.edit_message_text(
            "**Injection help**\n"
            "Upload the vial/label photo and I'll reply with usage basics, storage tips, and red-flag symptoms."
        )
        
    else:
        await query.edit_message_text(
            "Please choose one of the available options:\n"
            "• Scan Medicine Strip\n"
            "• Search by Name\n"
            "• Injection Info"
        )

async def analyze_medicine(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Analyze medicine from uploaded images using Gemini AI"""
    user_id = update.effective_user.id
    user_input = update.message.text if update.message.text else ""
    lang = detect_language(user_input)
    
    # Clear the user state after processing
    user_states[user_id] = None
    
    # Get the photo
    photo_file = await update.message.photo[-1].get_file()
    
    # Download image
    image_data = io.BytesIO()
    await photo_file.download_to_memory(image_data)
    image_data.seek(0)
    
    # Convert to PIL Image
    image = Image.open(image_data)
    
    await update.message.chat.send_action(action="typing")
    
    # Send analyzing message
    await update.message.reply_text(
        "Scanning your medicine… hang tight while I pull the highlights."
    )
    
    # Create concise prompt for medicine analysis
    medicine_prompt = f"""You are analyzing a medicine strip or package. Keep the reply short, friendly, and under 900 characters.

FORMAT EXACTLY:

**Quick ID**
• Name / strength / form

**How to Use**
• When to take
• How to take (with food? swallow whole?)

**Watch Outs**
• Common side effect
• Serious warning + when to call a doctor

**Avoid With**
• 1-2 key drug or food conflicts

**Extra Tips**
• Storage or special note

Use simple language so anyone can read it. One bullet = one short sentence."""

    try:
        # Prepare image for Gemini
        image_data.seek(0)
        image_bytes = image_data.getvalue()
        
        response = model.generate_content([medicine_prompt, Image.open(io.BytesIO(image_bytes))])
        analysis = response.text
        
        logger.info(f"Medicine analyzed for user {user_id}")
        
        # Split long messages if needed
        chunks = split_message(analysis, 4000)
        
        await update.message.reply_text("✅ **Medicine summary**\nHere’s what I found:")
        
        for chunk in chunks:
            await update.message.reply_text(chunk)
        
        await update.message.reply_text(
            "⚠️ This isn’t a prescription. Double-check with your doctor or pharmacist if anything feels off.\n"
            "Need another scan? Type `/medicine_scanner`."
        )
        
    except Exception as e:
        logger.error(f"Error analyzing medicine: {str(e)}", exc_info=True)
        await update.message.reply_text(
            f"Sorry, I couldn't analyze the medicine right now: {str(e)}\n\n"
            "Please ensure the image is clear and the medicine name is visible."
        )

async def analyze_prescription_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle prescription analysis when user sends a photo"""
    photo_file = await update.message.photo[-1].get_file()
    image_bytes = await photo_file.download_as_bytearray()
    await process_prescription_image(update, context, image_bytes, source_label="photo")

async def process_prescription_image(update: Update, context: ContextTypes.DEFAULT_TYPE, image_bytes: bytes, source_label: str = "photo"):
    """Run OCR + medical NLP via Gemini to extract prescription details"""
    user_id = update.effective_user.id
    user_states[user_id] = None
    
    await update.message.chat.send_action(action="typing")
    await update.message.reply_text("🧾 Reading your prescription…")
    
    prescription_prompt = """You are an OCR + medical NLP assistant. Extract the key details from this prescription image and keep the response under 900 characters.

FORMAT EXACTLY:

**Prescription Snapshot**
• Patient: [Name or "Not mentioned"]
• Doctor: [Name or "Not mentioned"]
• Hospital/Clinic: [Name or "Not mentioned"]
• Date: [Date or "Not mentioned"]

**Medicines**
1. [Medicine Name]
   • Dose: [mg/ml/units]
   • Frequency: [e.g., 1-0-1, twice a day]
   • Duration: [e.g., 5 days]
   • Instructions: [before food/after food/with water etc.]

(Repeat numbering for each medicine. If something is missing, write "Not mentioned".)

**Important Notes**
• [Special instructions or warnings]
• [When to contact doctor]

Keep language simple so any patient can understand."""
    
    try:
        image = Image.open(io.BytesIO(image_bytes))
        response = model.generate_content([prescription_prompt, image])
        summary = response.text.strip()
        
        chunks = split_message(summary, 4000)
        await update.message.reply_text("✅ Prescription summary ready:")
        for chunk in chunks:
            await update.message.reply_text(chunk)
        
        # Try to extract structured medicine schedule from the summary
        try:
            struct_prompt = f"""From the prescription summary below, extract all medicines into JSON.

PRESCRIPTION SUMMARY:
{summary}

Return ONLY valid JSON with this structure:
{{
  "medicines": [
    {{
      "name": "Paracetamol 500mg",
      "dose": "1 tablet",
      "frequency_pattern": "1-0-1",
      "frequency_text": "twice a day",
      "duration_days": 5,
      "instructions": "after food"
    }}
  ]
}}

Use null for unknown numeric values."""
            struct_resp = model.generate_content(struct_prompt)
            raw_json = struct_resp.text.strip().strip("`")
            
            # Handle possible ```json ... ``` wrapping
            if raw_json.startswith("```"):
                raw_json = raw_json.split("```", 2)[1]
                raw_json = raw_json.replace("json", "", 1).strip()
            
            data = json.loads(raw_json)
            meds = data.get("medicines", [])
            if meds:
                prescription_schedules[user_id] = meds
                await update.message.reply_text(
                    "📌 I've also saved this prescription as a schedule.\n"
                    "You can now use /reminder and just say \"all medicines from my prescription\" "
                    "to set smart reminders."
                )
        except Exception as e_json:
            logger.warning(f"Could not parse structured prescription data: {e_json}")
        
        await update.message.reply_text(
            "⚠️ Please follow your doctor's directions exactly. "
            "Share this summary with them if anything looks unclear.\n"
            "Need another one? Use /prescription again."
        )
        
        logger.info(f"Prescription analyzed for user {user_id} via {source_label}")
    except Exception as e:
        logger.error(f"Error analyzing prescription: {str(e)}", exc_info=True)
        await update.message.reply_text(
            "Sorry, I couldn't read that prescription. "
            "Please send a clearer image or PDF and try again."
        )

async def handle_document_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle document uploads (PDF/images) for prescription extraction."""
    user_id = update.effective_user.id
    state = user_states.get(user_id, None)
    document = update.message.document
    
    if not document:
        return
    
    if state == 'report':
        await update.message.reply_text(
            "I can only scan reports from clear photos right now. Please resend the report as an image using /report."
        )
        return
    if state != 'prescription':
        await update.message.reply_text(
            "Document received! Use /prescription before sending prescriptions so I know what to extract."
        )
        return
    
    file = await document.get_file()
    file_bytes = await file.download_as_bytearray()
    
    if document.mime_type == "application/pdf":
        if not PDF_TO_IMAGE_AVAILABLE:
            await update.message.reply_text(
                "PDF support isn't enabled on this server yet. "
                "Please send a clear photo of the prescription instead."
            )
            return
        
        try:
            pages = convert_from_bytes(file_bytes, dpi=200)
        except Exception as e:
            logger.error(f"PDF conversion failed: {str(e)}", exc_info=True)
            await update.message.reply_text(
                "I couldn't read that PDF. Please send a bright, clear image instead."
            )
            return
        
        if not pages:
            await update.message.reply_text("The PDF looked empty. Please double-check and resend.")
            return
        
        buffer = io.BytesIO()
        pages[0].save(buffer, format="PNG")
        await process_prescription_image(update, context, buffer.getvalue(), source_label="pdf")
    else:
        try:
            Image.open(io.BytesIO(file_bytes))
        except Exception:
            await update.message.reply_text(
                "Please upload the prescription as a PDF or a standard image format (JPG/PNG)."
            )
            return
        
        await process_prescription_image(update, context, file_bytes, source_label=document.mime_type or "document")

async def handle_report_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    callback_data = query.data
    user_id = update.effective_user.id
    
    if callback_data == "upload_photo":
        # Set user state to expect a medical report photo
        user_states[user_id] = 'report'
        
        await query.edit_message_text(
            "📸 Great! Drop the report photo here. Make sure the numbers are sharp and well lit."
        )
        
    elif callback_data == "upload_document":
        # Set user state to expect a medical report photo/document
        user_states[user_id] = 'report'
        
        await query.edit_message_text(
            "📄 Upload your PDF/image now. Once I receive it, I’ll flag the risky values."
        )
        
    elif callback_data == "report_type_blood":
        # Set user state to expect a medical report photo
        user_states[user_id] = 'report'
        
        await query.edit_message_text(
            "🩸 Blood tests selected. Send the report photo and I’ll highlight any risky numbers (CBC, lipids, glucose, etc.)."
        )
        
    elif callback_data == "report_type_xray":
        # Set user state to expect a medical report photo
        user_states[user_id] = 'report'
        
        await query.edit_message_text(
            "🦴 X-ray mode on. Share the scan photo so I can summarize the main findings to discuss with your doctor."
        )
        
    elif callback_data == "report_type_lab":
        # Set user state to expect a medical report photo
        user_states[user_id] = 'report'
        
        await query.edit_message_text(
            "🧪 General lab results selected. Send the page and I’ll explain which values need attention."
        )
        
    elif callback_data == "report_type_prescription":
        # Set user state to expect a medical report photo
        user_states[user_id] = 'report'
        
        await query.edit_message_text(
            "💊 Prescription mode on. Upload the note and I’ll outline the meds, timing, and safety pointers."
        )
        
    elif callback_data == "report_help":
        help_text = (
            "ℹ️ **Need help?**\n"
            "• Works for blood tests, x-rays, lab slips, prescriptions.\n"
            "• Take a bright, glare-free photo so the numbers are readable.\n"
            "• I’ll highlight risky values, but your doctor has the final say."
        )
        await query.edit_message_text(help_text)
        
    elif callback_data == "report_cancel":
        await query.edit_message_text(
            "❌ Report analysis cancelled. Come back anytime with /report."
        )

def check_single_instance():
    """Ensure only one instance of the bot is running"""
    # Check if PID file exists
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, 'r') as f:
                old_pid = int(f.read().strip())
            
            # Check if process with this PID is still running
            if psutil.pid_exists(old_pid):
                print("⚠️ Bot is already running! PID:", old_pid)
                print("Please stop the existing instance first.")
                sys.exit(1)
            else:
                # Process is dead, remove stale PID file
                os.remove(PID_FILE)
        except (ValueError, FileNotFoundError):
            # Invalid PID file, remove it
            try:
                os.remove(PID_FILE)
            except:
                pass
    
    # Write current PID to file
    with open(PID_FILE, 'w') as f:
        f.write(str(os.getpid()))
    
    # Register cleanup function to remove PID file on exit
    import atexit
    atexit.register(lambda: os.remove(PID_FILE) if os.path.exists(PID_FILE) else None)

# Run single instance check
check_single_instance()

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ====== ADD YOUR API KEYS HERE ======
TELEGRAM_BOT_TOKEN = "8278025927:AAEvKuqB6I-5htxxnyn0k93GEvRUjp74kRQ"
GEMINI_API_KEY = "AIzaSyAQInYwi9JTBtR0YEFY7B-BkGqek1Wl-Jk"  # Get from https://makersuite.google.com/app/apikey
GOOGLE_MAPS_API_KEY = "YOUR_GOOGLE_MAPS_API_KEY_HERE"  # Get from https://developers.google.com/maps/documentation/javascript/get-api-key

# Global state tracking for photo uploads
user_states = {}  # user_id -> state ('report', 'medicine', 'prescription', None)

# Configure Gemini
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('models/gemini-2.5-flash')
runtime.set_text_model(model)

# Global variables for conversation states
ASKING_BASIC_INFO, ASKING_SYMPTOMS, ASKING_FOLLOWUP, WAITING_FOR_IMAGE, WAITING_FOR_VACCINE_INFO = range(5)

# Store user consultations
user_consultations = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start the conversation and ask for basic information"""
    user_id = update.effective_user.id
    
    # Clear any previous consultation
    user_consultations.pop(user_id, None)
    users_waiting_for_diet_info.discard(user_id)
    users_waiting_for_vaccine_info.discard(user_id)
    
    # Detect language
    user_input = ' '.join(context.args) if context.args else update.message.text
    lang = detect_language(user_input)
    
    # Initialize user consultation
    user_consultations[user_id] = {
        "symptoms": [],
        "answers": [],
        "question_count": 0,
        "conversation": "",
        "basic_info": {},
        "language": lang
    }
    
    await update.message.reply_text(
        "**🩺 Medical Assistant**\n\n"
        "Hello! I'm here to help you with your health concerns. I can assist you with:\n\n"
        "• /report – Scan lab reports\n"
        "• /medicine_scanner – Scan medicine strips\n"
        "• /prescription – Read doctor prescriptions\n"
        "• /hospital – Find nearby hospitals\n"
        "• /pharmacy – Find pharmacies & compare prices\n"
        "• /updates – Official health advisories\n"
        "• /vaccine – Get vaccination schedules\n"
        "• /reminder – Set medicine reminders\n"
        "• /track – Track health data (BP, sugar, sleep, weight)\n"
        "• /diet – Personalized diet plans\n"
        "• /food – Ask about specific foods\n"
        "• /encyclopedia – Quick health encyclopedia\n"
        "• /emergency – Quick emergency help\n"
        "• /tips – Get helpful tips\n"
        "• /medicines – Get medicine information\n\n"
        "Please tell me:\n"
        "• Your age (e.g., 25 years)\n"
        "• Your gender (male/female/other)\n"
        "• Your area/country (e.g., Delhi, India or USA)\n\n"
        "What health concern brings you here today?"
    )
    
    return ASKING_BASIC_INFO

async def collect_basic_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Collect basic information (age, gender, location) before starting symptom collection"""
    user_id = update.effective_user.id
    basic_info_text = update.message.text
    
    logger.info(f"DEBUG: Received basic info from user {user_id}: '{basic_info_text}'")
    
    # If user triggered a diet plan while in conversation, route the response accordingly
    if user_id in users_waiting_for_diet_info:
        await handle_diet_info(update, context)
        user_consultations.pop(user_id, None)
        return ConversationHandler.END
    
    # If user is supplying vaccine info, route to vaccine flow
    if user_id in users_waiting_for_vaccine_info:
        users_waiting_for_vaccine_info.discard(user_id)
        await handle_vaccine_info(update, context)
        user_consultations.pop(user_id, None)
        return ConversationHandler.END
    
    if await maybe_route_location_request(user_id, update, context):
        user_consultations.pop(user_id, None)
        return ConversationHandler.END
    
    logger.info(f"User {user_id} provided basic info: {basic_info_text}")
    
    # Parse basic information
    basic_info = {
        "age": "",
        "gender": "",
        "location": ""
    }
    
    # Extract age
    import re
    age_match = re.search(r'(\d+)\s*(?:years?|yrs?|y)?', basic_info_text.lower())
    if age_match:
        basic_info["age"] = age_match.group(1) + " years"
    
    # Extract gender
    text_lower = basic_info_text.lower()
    # Use word boundaries to match exact words
    if re.search(r'\bfemale\b', text_lower):
        basic_info["gender"] = "female"
    elif re.search(r'\bmale\b', text_lower):
        basic_info["gender"] = "male"
    elif re.search(r'\bother\b', text_lower):
        basic_info["gender"] = "other"
    
    # Extract location (look for country names or city names)
    location_indicators = ["india", "usa", "uk", "canada", "australia", "delhi", "mumbai", "bangalore", "chennai", "kolkata", "pune", "hyderabad"]
    for indicator in location_indicators:
        if indicator in basic_info_text.lower():
            basic_info["location"] = indicator.title()
            break
    
    logger.info(f"DEBUG: Parsed basic info: {basic_info}")
    
    # Store basic info
    user_consultations[user_id]["basic_info"] = basic_info
    
    await update.message.reply_text(
        f"**Basic Information Received**\n\n"
        f"Age: {basic_info['age'] or 'Not specified'}\n"
        f"Gender: {basic_info['gender'] or 'Not specified'}\n"
        f"Location: {basic_info['location'] or 'Not specified'}\n\n"
        "Thank you! Now let's talk about your symptoms. What's bothering you today?"
    )
    
    return ASKING_SYMPTOMS

async def collect_initial_symptom(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Collect the initial symptom and start asking follow-up questions"""
    user_id = update.effective_user.id
    initial_symptom = update.message.text
    
    # Allow diet or vaccine flows to interrupt consultation gracefully
    if user_id in users_waiting_for_diet_info:
        await handle_diet_info(update, context)
        user_consultations.pop(user_id, None)
        return ConversationHandler.END
    if user_id in users_waiting_for_vaccine_info:
        users_waiting_for_vaccine_info.discard(user_id)
        await handle_vaccine_info(update, context)
        user_consultations.pop(user_id, None)
        return ConversationHandler.END
    
    if await maybe_route_location_request(user_id, update, context):
        user_consultations.pop(user_id, None)
        return ConversationHandler.END
    
    logger.info(f"User {user_id} initial symptom: {initial_symptom}")
    
    # Store initial symptom
    user_consultations[user_id]["symptoms"].append(initial_symptom)
    basic_info = user_consultations[user_id]["basic_info"]
    user_consultations[user_id]["conversation"] = f"""PATIENT INFORMATION:
Age: {basic_info.get('age', 'Not specified')}
Gender: {basic_info.get('gender', 'Not specified')}
Location: {basic_info.get('location', 'Not specified')}

Patient's initial complaint: {initial_symptom}

"""
    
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
            f"Question {user_consultations[user_id]['question_count']}:\n\n{question}"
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
    
    # Allow diet or vaccine flows to interrupt at follow-up stage
    if user_id in users_waiting_for_diet_info:
        await handle_diet_info(update, context)
        user_consultations.pop(user_id, None)
        return ConversationHandler.END
    if user_id in users_waiting_for_vaccine_info:
        users_waiting_for_vaccine_info.discard(user_id)
        await handle_vaccine_info(update, context)
        user_consultations.pop(user_id, None)
        return ConversationHandler.END
    
    if await maybe_route_location_request(user_id, update, context):
        user_consultations.pop(user_id, None)
        return ConversationHandler.END
    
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
            f"Question {user_consultations[user_id]['question_count']}:\n\n{question}"
        )
        
        return ASKING_FOLLOWUP
        
    except Exception as e:
        logger.error(f"Error in collect_followup_answer: {str(e)}", exc_info=True)
        await update.message.reply_text(f"Sorry, an error occurred: {str(e)}\n\nPlease try /start again.")
        return ConversationHandler.END

async def get_next_question(user_id):
    """Use Gemini to determine the next question or if ready for diagnosis"""
    consultation = user_consultations[user_id]
    lang = consultation.get('language', 'en')
    
    # Language-specific prompts
    if lang == 'te':
        prompt = f"""మీరు బాగుపడాలని సహాయం చేయడానికి ప్రయత్నిస్తున్నాను. మా చర్చ ఆధారంగా, తదుపరి ప్రశ్న ఏమిటి?

ఇప్పటివరకు జరిగిన చర్చ:
{consultation['conversation']}

అడిగిన ప్రశ్నల సంఖ్య: {consultation['question_count']}

సూచనలు:
- ఖచ్చితంగా 5 ప్రశ్నలు అడిగినట్లయితే, స్పందించండి: READY_FOR_DIAGNOSIS
- లేదా, మీ తదుపరి ప్రశ్నను మాత్రమే స్నేహపూర్వకంగా స్పందించండి
- గురించి అడగండి: ఎంత కాలంగా ఉంది, ఎంత బాధిస్తోంది, ఎక్కడ బాధిస్తోంది, ఇతర లక్షణాలు, మెరుగుపరచే/దెబ్బతేలే విషయాలు, గత ఆరోగ్యం
- ప్రశ్నలు వైద్యుడు విచారించేట్లుగా కాకుండా, శుభీక్షణి అడిగేట్లుగా ఉండాలి
- సాధారణ, రోజువారీ భాషను ఉపయోగించండి

మీ స్పందన ("READY_FOR_DIAGNOSIS" లేదా ఒక స్నేహపూర్వక ప్రశ్న):"""
    elif lang == 'hi':
        prompt = f"""मैं आपको बेहतर महसूस कराने में मदद करने की कोशिश कर रहा हूं। हमारी बातचीत के आधार पर, मुझे अगला क्या पूछना चाहिए?

अब तक की बातचीत:
{consultation['conversation']}

पूछे गए सवालों की संख्या: {consultation['question_count']}

निर्देश:
- यदि आपने बिल्कुल 5 सवाल पूछे हैं, तो जवाब दें: READY_FOR_DIAGNOSIS
- अन्यथा, केवल अपना अगला सवाल दोस्ताना अंदाज में बताएं
- पूछें: कितने दिन से है, कितनी तकलीफ है, कहां दर्द है, अन्य लक्षण, क्या बेहतर/बुरा बनाता है, पिछली सेहत
- सवाल डॉक्टर की तरह पूछने के बजाय, दोस्त की तरह पूछें
- सरल, रोजमर्रा की भाषा का उपयोग करें

आपका जवाब ("READY_FOR_DIAGNOSIS" या एक दोस्ताना सवाल):"""
    elif lang == 'es':
        prompt = f"""¡Estoy tratando de entender qué pasa para ayudarte a sentirte mejor! Basado en nuestra conversación, ¿qué debería preguntar después?

CONVERSACIÓN HASTA AHORA:
{consultation['conversation']}

NÚMERO DE PREGUNTAS HECHAS: {consultation['question_count']}

INSTRUCCIONES:
- Si has hecho exactamente 5 preguntas, responde: READY_FOR_DIAGNOSIS
- De lo contrario, responde SOLO con tu siguiente pregunta de forma amigable y conversacional
- Pregunta sobre: cuánto tiempo ha estado pasando, qué tan mal se siente, dónde duele exactamente, otros síntomas, qué lo mejora/empeora, historial de salud
- Haz que las preguntas suenen como un amigo cariñoso preguntando, no como un médico interrogando
- Usa lenguaje simple y cotidiano

Tu respuesta (ya sea "READY_FOR_DIAGNOSIS" o una pregunta amigable):"""
    elif lang == 'fr':
        prompt = f"""J'essaie de comprendre ce qui se passe pour vous aider à vous sentir mieux. En fonction de notre conversation, que devrais-je demander ensuite?

CONVERSATION JUSQU'À PRÉSENT:
{consultation['conversation']}

NOMBRE DE QUESTIONS POSÉES: {consultation['question_count']}

INSTRUCTIONS:
- Si vous avez posé exactement 5 questions, répondez: READY_FOR_DIAGNOSIS
- Sinon, répondez UNIQUEMENT avec votre prochaine question de manière amicale et conversationnelle
- Demandez: depuis combien de temps ça dure, à quel point ça fait mal, où exactement ça fait mal, d'autres symptômes, ce qui amélière/aggrave, antécédents de santé
- Faites en sorte que les questions sonnent comme un ami attentionné qui demande, pas comme un médecin qui interroge
- Utilisez un langage simple et quotidien

Votre réponse (soit "READY_FOR_DIAGNOSIS" soit une question amicale):"""
    else:
        prompt = f"""Hey! I'm trying to understand what's going on to help you feel better. Based on our conversation so far, what should I ask next?

CONVERSATION SO FAR:
{consultation['conversation']}

NUMBER OF QUESTIONS ASKED: {consultation['question_count']}

INSTRUCTIONS:
- If you've asked exactly 5 questions, respond with: READY_FOR_DIAGNOSIS
- Otherwise, respond with ONLY your next question in a friendly, conversational way
- Ask about: how long it's been going on, how bad it feels, where exactly it hurts, other symptoms, what makes it better/worse, past health stuff
- Make questions sound like a caring friend asking, not a doctor interrogating
- Use simple, everyday language

Your response (either "READY_FOR_DIAGNOSIS" or one friendly question):"""

    logger.info(f"DEBUG: Sending prompt to Gemini for user {user_id}, language: {lang}, question count: {consultation['question_count']}")
    
    try:
        response = model.generate_content(prompt)
        response_text = response.text.strip()
        
        logger.info(f"DEBUG: Gemini response for user {user_id}: '{response_text[:100]}...'")
        
        if "READY_FOR_DIAGNOSIS" in response_text:
            logger.info(f"DEBUG: Gemini says ready for diagnosis for user {user_id}")
            return None
        
        return response_text
    except Exception as e:
        logger.error(f"Error in get_next_question: {str(e)}", exc_info=True)
        # Return a fallback question if API fails
        lang = consultation.get('language', 'en')
        if lang == 'te':
            return "అయ్యో, నాకు సరైన ప్రశ్న ఆలోచించడంలో ఇబ్బంది అవుతోంది! మీరు ఇప్పటికీ ఎంత కాలంగా ఇలా ఉన్నారో చెప్పగలరా?"
        elif lang == 'hi':
            return "अरे, मुझे सही सवाल सोचने में दिक्कत हो रही है! क्या आप बता सकते हैं कि आपको ऐसा कितने दिनों से महसूस हो रहा है?"
        elif lang == 'es':
            return "¡Oh no, estoy teniendo problemas para pensar en la pregunta correcta! ¿Puedes contarme más sobre cuánto tiempo has estado sintiéndote así?"
        elif lang == 'fr':
            return "Oh non, j'ai du mal à trouver la bonne question! Pouvez-vous me dire depuis combien de temps vous vous sentez comme ça?"
        else:
            return "Oh no, I'm having trouble thinking of the right question! Can you tell me more about how long you've been feeling this way?"

async def provide_diagnosis(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id):
    """Provide final assessment based on all collected information"""
    logger.info(f"Providing diagnosis for user {user_id}")
    consultation = user_consultations[user_id]
    lang = consultation.get('language', 'en')
    
    # Language-specific diagnosis prompts
    if lang == 'te':
        diagnosis_prompt = f"""ఈ వైద్య సంప్రదింపు ఆధారంగా, ఈ ఖచ్చితమైన ఫార్మాట్‌లో స్పష్టమైన, సరళమైన అంచనా అందించండి:

{consultation['conversation']}

నేను గమనించినది

సారాంశం

{consultation['basic_info'].get('age', 'Age not specified')} సంవత్సరాల {consultation['basic_info'].get('gender', 'gender not specified')} {consultation['basic_info'].get('location', 'location not specified')} నుండి

• [ప్రధాన లక్షణం 1]
• [ప్రధాన లక్షణం 2] 
• [వ్యవధి/తీవ్రత గురించి ముఖ్యమైన వివరం]
• [ఏదైనా ముఖ్యమైన ట్రిగ్గర్లు లేదా ఉపశమనకారకాలు]

అత్యధికంగా సంభవించేది

1. [ప్రాథమిక స్థితి] - [సంక్షిప్త సరళ వివరణ]
2. [ద్వితీయ స్థితి] - [సంక్షిప్త సరళ వివరణ]  
3. [ఇతర సాధ్యం] - [సంక్షిప్త సరళ వివరణ]

ఎంత విశ్వాసం

• [ప్రాథమిక స్థితి]: [X]%
• [ద్వితీయ స్థితి]: [Y]%
• [ఇతర]: [Z]%

ఇప్పుడు చేయాల్సింది

• [వెంటనే చర్య]
• [తదుపరి 24-48 గంటల్లో]
• [వైద్యుడిని ఎప్పుడు చూడాలి]

ఎప్పుడు వెంటనే వైద్యుడిని చూడాలి

• [ఎర్రజెండా సంకేతాలు]
• [హెచ్చరిక లక్షణాలు]

ఇంట్లో చేయగలిగే చికిత్స

• [సురక్షిత ఉపశామక చర్యలు]
• [నిద్ర, విశ్రాంతి]
• [ఆహారం, ద్రవాలు]

నివారించాల్సినవి

• [ప్రస్తుత దెబ్బతేలే కారకాలు]
• [సాధారణ ట్రిగ్గర్లు]

డాక్టర్‌కి చెప్పాల్సినది

• [ముఖ్యమైన లక్షణాలు]
• [వ్యవధి, తీవ్రత]
• [మీరు ఇప్పటివరకు ప్రయత్నించినది]

ముఖ్యమైన హెచ్చరిక: ఇది వైద్య సలహా కాదు. తీవ్రమైన లక్షణాలు ఉంటే వెంటనే వైద్యుడిని సంప్రదించండి."""
    elif lang == 'hi':
        diagnosis_prompt = f"""इस चिकित्सा परामर्श के आधार पर, इस सटीक प्रारूप में एक स्पष्ट, सरल मूल्यांकन प्रदान करें:

{consultation['conversation']}

यहां मैंने जो देखा

सारांश

{consultation['basic_info'].get('age', 'Age not specified')} वर्षीय {consultation['basic_info'].get('gender', 'gender not specified')} {consultation['basic_info'].get('location', 'location not specified')} से

• [मुख्य लक्षण 1]
• [मुख्य लक्षण 2] 
• [अवधि/गंभीरता के बारे में महत्वपूर्ण विवरण]
• [कोई महत्वपूर्ण ट्रिगर या राहत कारक]

सबसे संभावित

1. [प्राथमिक स्थिति] - [संक्षिप्त सरल स्पष्टीकरण]
2. [द्वितीयक स्थिति] - [संक्षिप्त सरल स्पष्टीकरण]  
3. [अन्य संभावना] - [संक्षिप्त सरल स्पष्टीकरण]

कितना विश्वास

• [प्राथमिक स्थिति]: [X]%
• [द्वितीयक स्थिति]: [Y]%
• [अन्य]: [Z]%

अब क्या करें

• [तत्काल कार्रवाई]
• [अगले 24-48 घंटों में]
• [डॉक्टर को कब देखें]

जब तुरंत डॉक्टर देखें

• [रेड फ्लैग संकेत]
• [चेतावनी लक्षण]

घरेलू उपचार

• [सुरक्षित राहत उपाय]
• [आराम, विश्राम]
• [आहार, तरल पदार्थ]

बचने के लिए

• [वर्तमान परेशान करने वाले कारक]
• [सामान्य ट्रिगर]

डॉक्टर को बताएं

• [महत्वपूर्ण लक्षण]
• [अवधि, गंभीरता]
• [आपने अब तक क्या प्रयास किया है]

महत्वपूर्ण चेतावनी: यह चिकित्सा सलाह नहीं है। गंभीर लक्षणों पर तुरंत डॉक्टर से परामर्श करें।"""
    else:
        diagnosis_prompt = f"""Based on this medical consultation, provide a clear, simple assessment in this exact format:

{consultation['conversation']}

Here is what I observed

Summary

{consultation['basic_info'].get('age', 'Age not specified')}-year-old {consultation['basic_info'].get('gender', 'gender not specified')} from {consultation['basic_info'].get('location', 'location not specified')}

• [Main symptom 1]
• [Main symptom 2] 
• [Key detail about duration/severity]
• [Any important triggers or relieving factors]

What's Most Likely

1. [Primary condition] - [Brief simple explanation]
2. [Secondary condition] - [Brief simple explanation]  
3. [Other possibility] - [Brief simple explanation]

How Confident

• [Primary condition]: [X]%
• [Secondary condition]: [Y]%
• [Other]: [Z]%

What to Do Now

• [Immediate action]
• [Next 24-48 hours]
• [When to see doctor]

When to See Doctor Immediately

• [Red flag signs]
• [Warning symptoms]

Home Care

• [Safe relief measures]
• [Rest, sleep]
• [Food, drink]

Avoid

• [Current aggravating factors]
• [Common triggers]

Tell the Doctor

• [Key symptoms]
• [Duration, severity]
• [What you've tried so far]

IMPORTANT: This is not medical advice. See a doctor for severe symptoms."""

    await update.message.chat.send_action(action="typing")
    
    try:
        response = model.generate_content(diagnosis_prompt)
        diagnosis = response.text
        
        logger.info(f"Diagnosis generated for user {user_id}")
        
        # Split long messages if needed
        chunks = split_message(diagnosis, 4000)
        
        # Language-specific completion messages
        if lang == 'te':
            await update.message.reply_text("✅ అంచనా పూర్తయింది\n\nమీ లక్షణాల ఆధారంగా నా విశ్లేషణ ఇక్కడ ఉంది:")
        elif lang == 'hi':
            await update.message.reply_text("✅ मूल्यांकन पूर्ण हुआ\n\nआपके लक्षणों के आधार पर मेरा विश्लेषण यहां है:")
        elif lang == 'es':
            await update.message.reply_text("✅ Evaluación Completa\n\nAquí está mi análisis basado en tus síntomas:")
        elif lang == 'fr':
            await update.message.reply_text("✅ Évaluation Terminée\n\nVoici mon analyse basée sur vos symptômes :")
        else:
            await update.message.reply_text("✅ Assessment Complete\n\nHere's my analysis based on your symptoms:")
        
        for chunk in chunks:
            await update.message.reply_text(chunk)
        
        # Language-specific disclaimer
        if lang == 'te':
            disclaimer = ("\n━━━━━━━━━━━━━━━━━━\n"
                         "⚕ గుర్తుంచుకోండి: ఇది AI అంచనా సాధనం, వృత్తి వైద్య సలహాకు ప్రత్యామ్నాయం కాదు. "
                         "సరైన రోగ నిర్ధారణ మరియు చికిత్స కోసం అర్హత కలిగిన ఆరోగ్య సంరక్షణ ప్రదాతను సంప్రదించండి.\n\n"
                         "🏥 **ఇతర ఫీచర్లు:**\n"
                         "• /diet - వ్యక్తిగత ఆహార ప్రణాళికలు\n"
                         "• /food - నిర్దిష్ట ఆహారాల గురించి అడగండి\n"
                         "• /encyclopedia - శీఘ్ర ఆరోగ్య విజ్ఞానసర్వస్వం\n"
                         "• /pharmacy - ఫార్మసీలను కనుగొనండి & ధరలను పోల్చండి\n"
                         "• /emergency - తక్షణ అత్యవసర సహాయం\n"
                         "• /updates - అధికారిక ఆరోగ్య సలహాలు\n"
                         "• /hospital - సమీపంలోని ఆసుపత్రులను కనుగొనండి\n"
                         "• /vaccine - టీకా షెడ్యూల్‌లను పొందండి\n"
                         "• /reminder - మందుల రిమైండర్‌లను సెట్ చేయండి\n"
                         "• /tips - ఉపయోగకరమైన చిట్కాలను పొందండి\n"
                         "• /medicines - మందుల సమాచారాన్ని పొందండి\n"
                         "• /report - వైద్య నివేదికలను విశ్లేషించండి\n"
                         "• /medicine_scanner - మందుల స్ట్రిప్‌లను స్కాన్ చేయండి\n"
                         "• /prescription - డాక్టర్ ప్రిస్క్రిప్షన్‌లను స్కాన్ చేయండి\n"
                         "• /start - కొత్త సంప్రదింపును ప్రారంభించండి\n"
                         "• /cancel - ప్రస్తుత సంప్రదింపును ముగించండి\n\n"
                         "మీరు ఇంకే సహాయం కావాలా? 💙")
        elif lang == 'hi':
            disclaimer = ("\n━━━━━━━━━━━━━━━━━━\n"
                         "⚕ याद रखें: यह एक AI मूल्यांकन उपकरण है, पेशेवर चिकित्सा सलाह का विकल्प नहीं। "
                         "उचित निदान और उपचार के लिए कृपया योग्य स्वास्थ्य सेवा प्रदाता से परामर्श करें।\n\n"
                         "🏥 **अन्य सुविधाएं:**\n"
                         "• /diet - व्यक्तिगत आहार योजनाएं\n"
                         "• /food - विशिष्ट खाद्य पदार्थों के बारे में पूछें\n"
                         "• /encyclopedia - त्वरित स्वास्थ्य विश्वकोश\n"
                         "• /pharmacy - फार्मेसियां खोजें और कीमतों की तुलना करें\n"
                         "• /emergency - तत्काल आपातकालीन सहायता\n"
                         "• /updates - आधिकारिक स्वास्थ्य सलाह\n"
                         "• /hospital - निकटवर्ती अस्पताल खोजें\n"
                         "• /vaccine - टीकाकरण कार्यक्रम प्राप्त करें\n"
                         "• /reminder - दवा अनुस्मारक सेट करें\n"
                         "• /tips - उपयोगी युक्तियां प्राप्त करें\n"
                         "• /medicines - दवा की जानकारी प्राप्त करें\n"
                         "• /report - चिकित्सा रिपोर्ट का विश्लेषण करें\n"
                         "• /medicine_scanner - दवा की पट्टियां स्कैन करें\n"
                         "• /prescription - डॉक्टर के पर्चे स्कैन करें\n"
                         "• /start - नई सलाह शुरू करें\n"
                         "• /cancel - वर्तमान सलाह समाप्त करें\n\n"
                         "क्या आपको और कोई मदद चाहिए? 💙")
        elif lang == 'es':
            disclaimer = ("\n━━━━━━━━━━━━━━━━━━\n"
                         "⚕ Recuerda: Esta es una herramienta de evaluación de IA, no un reemplazo del consejo médico profesional. "
                         "Por favor, consulta con un proveedor de atención médica calificado para un diagnóstico y tratamiento adecuados.\n\n"
                         "🏥 **Otras características:**\n"
                         "• /diet - Planes de dieta personalizados\n"
                         "• /food - Preguntar sobre alimentos específicos\n"
                         "• /encyclopedia - Enciclopedia médica rápida\n"
                         "• /pharmacy - Encontrar farmacias y comparar precios\n"
                         "• /emergency - Ayuda de emergencia rápida\n"
                         "• /updates - Asesoramientos oficiales de salud\n"
                         "• /hospital - Encontrar hospitales cercanos\n"
                         "• /vaccine - Obtener calendarios de vacunación\n"
                         "• /reminder - Establecer recordatorios de medicamentos\n"
                         "• /tips - Obtener consejos útiles\n"
                         "• /medicines - Obtener información de medicamentos\n"
                         "• /report - Analizar informes médicos\n"
                         "• /medicine_scanner - Escanear cajas de medicamentos\n"
                         "• /prescription - Escanear recetas médicas\n"
                         "• /start - Iniciar nueva consulta\n"
                         "• /cancel - Finalizar consulta actual\n\n"
                         "¿Necesitas ayuda con algo más? 💙")
        elif lang == 'fr':
            disclaimer = ("\n━━━━━━━━━━━━━━━━━━\n"
                         "⚕ Rappelez-vous : Ceci est un outil d'évaluation IA, pas un remplacement des conseils médicaux professionnels. "
                         "Veuillez consulter un professionnel de la santé qualifié pour un diagnostic et un traitement appropriés.\n\n"
                         "🏥 **Autres fonctionnalités :**\n"
                         "• /diet - Plans de régime personnalisés\n"
                         "• /food - Demander sur des aliments spécifiques\n"
                         "• /encyclopedia - Encyclopédie médicale rapide\n"
                         "• /pharmacy - Trouver des pharmacies et comparer les prix\n"
                         "• /emergency - Aide d'urgence rapide\n"
                         "• /updates - Conseils de santé officiels\n"
                         "• /hospital - Trouver des hôpitaux à proximité\n"
                         "• /vaccine - Obtenir les calendriers de vaccination\n"
                         "• /reminder - Définir des rappels de médicaments\n"
                         "• /tips - Obtenir des conseils utiles\n"
                         "• /medicines - Obtenir des informations sur les médicaments\n"
                         "• /report - Analyser les rapports médicaux\n"
                         "• /medicine_scanner - Scanner les boîtes de médicaments\n"
                         "• /prescription - Scanner les ordonnances médicales\n"
                         "• /start - Nouvelle consultation\n"
                         "• /cancel - Terminer la consultation actuelle\n\n"
                         "Avez-vous besoin d'aide pour autre chose ? 💙")
        else:
            disclaimer = ("\n━━━━━━━━━━━━━━━━━━\n"
                         "⚕ Remember: This is an AI assessment tool, not a replacement for professional medical advice. "
                         "Please consult with a qualified healthcare provider for proper diagnosis and treatment.\n\n"
                         "🏥 **Other Features:**\n"
                         "• /diet - Personalized diet plans\n"
                         "• /food - Ask about specific foods\n"
                         "• /encyclopedia - Quick health encyclopedia\n"
                         "• /pharmacy - Find pharmacies & compare prices\n"
                         "• /emergency - Quick emergency help\n"
                         "• /updates - Official health advisories\n"
                         "• /hospital - Find nearby hospitals\n"
                         "• /vaccine - Get vaccination schedules\n"
                         "• /reminder - Set medicine reminders\n"
                         "• /tips - Get helpful tips\n"
                         "• /medicines - Get medicine information\n"
                         "• /report - Analyze medical reports\n"
                         "• /medicine_scanner - Scan medicine strips\n"
                         "• /prescription - Scan doctor prescriptions\n"
                         "• /start - Start a new consultation\n"
                         "• /cancel - End current consultation\n\n"
                         "Would you like help with anything else? 💙")
        
        await update.message.reply_text(disclaimer)
        
        # Clear consultation data but store for tips
        completed_diagnoses[user_id] = consultation['conversation']
        del user_consultations[user_id]
        logger.info(f"Consultation completed for user {user_id}")
        
    except Exception as e:
        logger.error(f"Error in provide_diagnosis: {str(e)}", exc_info=True)
        if "API_KEY" in str(e) or "invalid" in str(e).lower():
            if lang == 'te':
                await update.message.reply_text(
                    "API కాన్ఫిగరేషన్ లోపం\n\n"
                    "Gemini API కీ చెల్లదు లేదా కనుగొనబడలేదు. "
                    "దయచేసి మీ GEMINI_API_KEY ను కోడ్‌లో తనిఖీ చేయండి.\n\n"
                    "మీ కీని పొందండి: https://makersuite.google.com/app/apikey"
                )
            elif lang == 'hi':
                await update.message.reply_text(
                    "API कॉन्फ़िगरेशन त्रुटि\n\n"
                    "जेमिनी API कुंजी अमान्य या गुम है। "
                    "कृपया कोड में अपनी GEMINI_API_KEY जांचें।\n\n"
                    "अपनी कुंजी प्राप्त करें: https://makersuite.google.com/app/apikey"
                )
            elif lang == 'es':
                await update.message.reply_text(
                    "Error de Configuración de API\n\n"
                    "La clave API de Gemini parece ser inválida o faltante. "
                    "Por favor, verifica tu GEMINI_API_KEY en el código.\n\n"
                    "Obtén tu clave de: https://makersuite.google.com/app/apikey"
                )
            elif lang == 'fr':
                await update.message.reply_text(
                    "Erreur de Configuration API\n\n"
                    "La clé API Gemini semble invalide ou manquante. "
                    "Veuillez vérifier votre GEMINI_API_KEY dans le code.\n\n"
                    "Obtenez votre clé de: https://makersuite.google.com/app/apikey"
                )
            else:
                await update.message.reply_text(
                    "API Configuration Error\n\n"
                    "The Gemini API key appears to be invalid or missing. "
                    "Please check your GEMINI_API_KEY in the code.\n\n"
                    "Get your key from: https://makersuite.google.com/app/apikey"
                )
        else:
            if lang == 'te':
                await update.message.reply_text(f"క్షమించండి, రోగ నిర్ధారణ జనరేట్ చేసేటప్పుడు లోపం సంభవించింది: {str(e)}")
            elif lang == 'hi':
                await update.message.reply_text(f"क्षमा करें, निदान उत्पन्न करते समय एक त्रुटि हुई: {str(e)}")
            elif lang == 'es':
                await update.message.reply_text(f"Lo siento, ocurrió un error al generar el diagnóstico: {str(e)}")
            elif lang == 'fr':
                await update.message.reply_text(f"Désolé, une erreur s'est produite lors de la génération du diagnostic: {str(e)}")
            else:
                await update.message.reply_text(f"Sorry, an error occurred while generating diagnosis: {str(e)}")
    
    return ConversationHandler.END

def looks_like_emergency_issue(text: str) -> bool:
    """Heuristically detect if the user text describes an emergency issue"""
    if not text:
        return False
    text_lower = text.lower()
    if text_lower.startswith(("issue", "problem", "symptom", "emergency", "accident", "help me")):
        return True
    return any(keyword in text_lower for keyword in EMERGENCY_ISSUE_KEYWORDS)

async def send_personalized_first_aid(message, issue_text: str):
    """Generate personalized first-aid guidance for the described issue"""
    prompt = f"""You are an emergency first-aid assistant.
The user describes this emergency: "{issue_text}".

Provide concise, calming, and actionable guidance strictly within basic first aid.

Format (keep under 900 characters):
🚑 **Emergency overview**
• 1–2 bullets summarising the risk and telling them to call local emergency number (112/108/911).

🧰 **First-aid kit check**
• List up to 5 relevant items from a home/vehicle kit and why they help.

🩺 **Do right now**
• 4–5 short bullet instructions (no professional procedures).

🕒 **While ambulance is on the way**
• 2–3 calming / monitoring tips (mention staying with the person, monitoring breathing, having medical info ready).

End with a clear disclaimer to follow licensed medical professionals once responders arrive."""
    try:
        response = model.generate_content(prompt)
        guidance = response.text
        logger.info("Provided personalized first-aid guidance")
    except Exception as exc:
        logger.error(f"Error generating first-aid guidance: {exc}", exc_info=True)
        guidance = (
            "🚑 **Emergency overview**\n"
            "• Call your local emergency number immediately (112/108/911).\n"
            "• Keep the person still and monitored.\n\n"
            "🧰 **First-aid kit check**\n"
            "• Sterile gauze or clean cloths\n"
            "• Disposable gloves\n"
            "• Antiseptic wipes\n"
            "• Pain reliever prescribed by doctor\n"
            "• Phone with emergency contacts\n\n"
            "🩺 **Do right now**\n"
            "• Ensure airway is clear and control any visible bleeding with firm pressure.\n"
            "• Help them rest in a comfortable, safe position.\n"
            "• Avoid food, drinks, or medicines unless already prescribed for this emergency.\n"
            "• Keep monitoring for changes in breathing or responsiveness.\n\n"
            "🕒 **While ambulance is on the way**\n"
            "• Stay calm, reassure them, and note any changes to tell paramedics.\n"
            "• Keep their medical history/medicine list handy.\n\n"
            "⚠️ Follow professional medical advice as soon as responders arrive."
        )
    for chunk in split_message(guidance, 3500):
        await message.reply_text(chunk)

async def fetch_hospital_info_text(user_input: str, location_text: str) -> str:
    """Use Gemini to fetch hospital suggestions for the provided location"""
    hospital_prompt = f"""User location or clue: "{user_input}".
Show a SHORT, EASY-TO-READ list of nearby hospitals or clinics.

FORMAT (keep under 900 characters):

🏥 **Hospitals near {location_text}**
• [Hospital 1] – [Area] – [Emergency/General]
• [Hospital 2] – [Area] – [Emergency/General]
• [Hospital 3] – [Area] – [Emergency/General]

📞 If you know an emergency number for this region, include it briefly.
If you don't have local data, say you don't have exact hospitals and give 2–3 simple search tips.
Use bullet points, not long paragraphs."""
    response = model.generate_content(hospital_prompt)
    return response.text
async def analyze_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Analyze medical images using Gemini Vision"""
    user_id = update.effective_user.id
    logger.info(f"User {user_id} sent an image for analysis")
    
    # Get the photo file
    photo_file = await update.message.photo[-1].get_file()
    
    await update.message.chat.send_action(action="typing")
    
    try:
        # Download image bytes
        image_bytes = await photo_file.download_as_bytearray()
        
        # Create PIL Image
        image = Image.open(io.BytesIO(image_bytes))
        
        # Use Gemini Vision model
        vision_model = genai.GenerativeModel('models/gemini-2.5-flash')
        
        # Prompt for medical image analysis
        prompt = """You are a medical imaging assistant. Analyze the attached photo and respond in clear, caring language.

Your response MUST follow this structure:

1. Observation:
   - Describe the visible features, symptoms, or objects in plain language.

2. What it might indicate:
   - Mention possible causes or conditions (mild vs serious). Be honest if multiple possibilities exist.

3. Severity check:
   - State whether it looks mild, moderate, or potentially serious. If the image is unclear or low quality, say so and ask for a clearer photo.

4. Next steps:
   - Advise whether home care is reasonable (include 2–3 simple steps) or if they should see a doctor/ER, with reasons.

5. Remind them that this is AI assistance, not a diagnosis, and to consult a healthcare professional for confirmation.

If the image is unrelated to health or too blurry, gently say you cannot analyze it and request a clearer medical photo.

Tone: supportive, concise, never alarmist."""
        
        response = vision_model.generate_content([prompt, image])
        analysis = response.text
        
        logger.info(f"Image analysis completed for user {user_id}")
        
        # Split long messages if needed
        chunks = split_message(analysis, 4000)
        
        await update.message.reply_text("🔍 Image Analysis Complete\n\nHere's my assessment:")
        
        for chunk in chunks:
            await update.message.reply_text(chunk)
        
        # Clear user state after analysis
        user_states[user_id] = None
        
        await update.message.reply_text(
            "\n━━━━━━━━━━━━━━━━━━\n"
            "⚕ Remember: This is an AI analysis tool, not a replacement for professional medical diagnosis. "
            "Please consult with a qualified healthcare provider for proper evaluation.\n\n"
            "🏥 **Other Features Available:**\n"
            "• /diet - Personalized diet plans\n"
            "• /food - Ask about specific foods\n"
            "• /encyclopedia - Quick health encyclopedia\n"
            "• /pharmacy - Find pharmacies & compare prices\n"
            "• /emergency - Quick emergency help\n"
            "• /updates - Official health advisories\n"
            "• /hospital - Find nearby hospitals\n"
            "• /vaccine - Get vaccination schedules\n"
            "• /reminder - Set medicine reminders\n"
            "• /tips - Get helpful tips\n"
            "• /medicines - Get medicine information\n"
            "• /report - Analyze medical reports\n"
            "• /medicine_scanner - Scan medicine strips\n"
            "• /prescription - Scan doctor prescriptions\n"
            "• /start - Start a new consultation\n"
            "• /cancel - End current consultation\n\n"
            "Would you like help with anything else? 💙"
        )
        
    except Exception as e:
        logger.error(f"Error in analyze_image: {str(e)}", exc_info=True)
        await update.message.reply_text(
            f"❌ Error analyzing image: {str(e)}\n\n"
            "Please try again or ensure you're sending a clear medical image."
        )

async def tips_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Provide tips only for completed diagnosis"""
    user_id = update.effective_user.id
    
    # Check if user is in active consultation
    if user_id in user_consultations:
        await update.message.reply_text(
            "Please complete your current consultation first with /start, then you can ask for tips!\n\n"
            "Or if you want to end this consultation, use /cancel"
        )
        return
    
    # Check if user has a completed diagnosis
    if user_id not in completed_diagnoses:
        await update.message.reply_text(
            "I don't have any recent diagnosis to provide tips for. "
            "Please start a new consultation with /start first!"
        )
        return
    
    consultation_text = completed_diagnoses[user_id]
    
    tips_prompt = f"""Based on this completed consultation, provide ONLY the tips section in this exact format:

CONSULTATION:
{consultation_text}

Please respond with ONLY the tips section in this format:
HERE ARE SOME TIPS THAT MIGHT HELP:
1. [Tip 1]: [Brief explanation]
2. [Tip 2]: [Brief explanation]
3. [Tip 3]: [Brief explanation]
4. [Tip 4]: [Brief explanation]
5. [Tip 5]: [Brief explanation]

If symptoms persist, consult a doctor.

Wishing you a speedy recovery.

No other sections, just the tips!"""

    await update.message.chat.send_action(action="typing")
    
    try:
        response = model.generate_content(tips_prompt)
        tips = response.text
        
        logger.info(f"Tips provided for user {user_id}")
        
        # Split long messages if needed
        chunks = split_message(tips, 4000)
        
        for chunk in chunks:
            await update.message.reply_text(chunk)
        
        await update.message.reply_text(
            "\n━━━━━━━━━━━━━━━━━━\n"
            "💡 Remember: These tips are general advice. For personalized care, always consult a healthcare provider.\n\n"
            "🏥 **Other Features:**\n"
            "• /diet - Personalized diet plans\n"
            "• /food - Ask about specific foods\n"
            "• /encyclopedia - Quick health encyclopedia\n"
            "• /pharmacy - Find pharmacies & compare prices\n"
            "• /emergency - Quick emergency help\n"
            "• /updates - Official health advisories\n"
            "• /hospital - Find nearby hospitals\n"
            "• /vaccine - Get vaccination schedules\n"
            "• /reminder - Set medicine reminders\n"
            "• /medicines - Get medicine information\n"
            "• /report - Analyze medical reports\n"
            "• /medicine_scanner - Scan medicine strips\n"
            "• /prescription - Scan doctor prescriptions\n"
            "• /start - Start a new consultation\n"
            "• /cancel - End current consultation"
        )
        
    except Exception as e:
        logger.error(f"Error in tips_command: {str(e)}", exc_info=True)
        await update.message.reply_text(f"Sorry, I couldn't generate tips right now: {str(e)}")

async def medicines_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Provide medicine information for completed diagnosis"""
    user_id = update.effective_user.id
    
    # Check if user is in active consultation
    if user_id in user_consultations:
        await update.message.reply_text(
            "Please complete your current consultation first with /start, then you can ask for medicine information!\n\n"
            "Or if you want to end this consultation, use /cancel"
        )
        return
    
    # Check if user has a completed diagnosis
    if user_id not in completed_diagnoses:
        await update.message.reply_text(
            "I don't have any recent diagnosis to provide medicine information for. "
            "Please start a new consultation with /start first!"
        )
        return
    
    consultation_text = completed_diagnoses[user_id]
    
    medicines_prompt = f"""Based on this completed consultation, provide medicine information in this exact format:

CONSULTATION:
{consultation_text}

Please respond with medicine information in this friendly, caring format:
MEDICINE INFORMATION:
For [condition] relief, you can try over-the-counter medications like:

- [Medicine 1]: [Brief description]
- [Medicine 2]: [Brief description] 
- [Medicine 3]: [Brief description]

However, please consult a doctor or pharmacist before taking any medication, especially if you have:
- Pre-existing medical conditions
- Allergies
- Are pregnant or breastfeeding

They can recommend the best option for you.

Also, if your symptoms are severe, frequent, or persistent, consult a doctor to rule out any underlying conditions.

IMPORTANT: This is not medical advice. Always consult healthcare professionals before taking any medication.

Keep it helpful but cautious. Remember you're not a doctor."""

    await update.message.chat.send_action(action="typing")
    
    try:
        response = model.generate_content(medicines_prompt)
        medicines_info = response.text
        
        logger.info(f"Medicines info provided for user {user_id}")
        
        # Split long messages if needed
        chunks = split_message(medicines_info, 4000)
        
        for chunk in chunks:
            await update.message.reply_text(chunk)
        
        # Ask if user wants to set a reminder
        await update.message.reply_text(
            "\n━━━━━━━━━━━━━━━━━━\n"
            "⏰ Would you like to set a reminder for taking these medicines?\n\n"
            "I can remind you at specific times (e.g., morning, evening, or specific hours).\n\n"
            "Type /reminder to set up medicine reminders!"
        )
        
        await update.message.reply_text(
            "\n━━━━━━━━━━━━━━━━━━\n"
            "💡 Remember: This is general medicine information. Always consult healthcare professionals before taking any medication.\n\n"
            "🏥 **Other Features:**\n"
            "• /diet - Personalized diet plans\n"
            "• /food - Ask about specific foods\n"
            "• /encyclopedia - Quick health encyclopedia\n"
            "• /pharmacy - Find pharmacies & compare prices\n"
            "• /emergency - Quick emergency help\n"
            "• /updates - Official health advisories\n"
            "• /hospital - Find nearby hospitals\n"
            "• /vaccine - Get vaccination schedules\n"
            "• /reminder - Set medicine reminders\n"
            "• /medicines - Get medicine information\n"
            "• /report - Analyze medical reports\n"
            "• /medicine_scanner - Scan medicine strips\n"
            "• /prescription - Scan doctor prescriptions\n"
            "• /start - Start a new consultation\n"
            "• /cancel - End current consultation"
        )
        
    except Exception as e:
        logger.error(f"Error in medicines_command: {str(e)}", exc_info=True)
        await update.message.reply_text(f"Sorry, I couldn't generate medicine information right now: {str(e)}")

async def hospital_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Find nearby hospitals - default approach without API key"""
    user_id = update.effective_user.id
    
    # Add user to hospital waiting set
    users_waiting_for_hospital.add(user_id)
    
    await update.message.reply_text(
        "🏥 To provide you with more accurate information, could you please share your location or city? "
        "That way, I can suggest hospitals near you.\n\n"
        "You can:\n"
        "• Type your city name (e.g., 'New York')\n"
        "• Share your location using the 📎 button\n\n"
        "⚠ Note: I'll help you find hospitals using general search suggestions."
    )

# Store users waiting for hospital location
users_waiting_for_hospital = set()
users_waiting_for_pharmacy = set()

async def maybe_route_location_request(user_id, update, context):
    """If user owes location for hospital/pharmacy, handle it here."""
    waiting = False
    if user_id in users_waiting_for_hospital or user_id in users_waiting_for_pharmacy:
        waiting = True
        await handle_location_response(update, context)
    return waiting

async def pharmacy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Help users find pharmacies and compare medicine prices"""
    user_id = update.effective_user.id
    text = update.message.text or ""
    parts = text.split(" ", 1)
    
    if len(parts) == 1 or not parts[1].strip():
        await update.message.reply_text(
            "💊 **Pharmacy & Price Finder**\n\n"
            "Use it like this:\n"
            "• `/pharmacy Augmentin 625`\n"
            "• `/pharmacy Dolo 650`\n\n"
            "I'll then ask for your location to show nearby pharmacies, online prices, and cheaper alternatives."
        )
        return
    
    medicine_name = parts[1].strip()
    
    if not hasattr(context, "user_data"):
        context.user_data = {}
    context.user_data[f"pharmacy_medicine_{user_id}"] = medicine_name
    users_waiting_for_pharmacy.add(user_id)
    
    await update.message.reply_text(
        "📍 Please share your location or type your area/city so I can search for pharmacies near you.\n\n"
        "You can:\n"
        "• Type your area (e.g., \"Kukatpally, Hyderabad\")\n"
        "• Or use the 📎 button to share GPS location."
        )

async def food_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Answer specific food questions in simple terms"""
    user_text = update.message.text or ""
    parts = user_text.split(" ", 1)
    
    if len(parts) == 1 or not parts[1].strip():
        await update.message.reply_text(
            "**Food Checker**\n\n"
            "Ask me things like:\n"
            "• `/food Is rice good for weight loss?`\n"
            "• `/food Is coffee ok during periods?`\n"
            "• `/food Is banana safe for diabetes?`"
        )
        return
    
    question = parts[1].strip()
    await update.message.chat.send_action(action="typing")
    
    food_prompt = f"""Answer this food question in 6–8 short bullet points, in simple language:

QUESTION: {question}

FORMAT:

**Short answer**
• [1 line yes/no + tiny nuance]

**Good parts**
• [Benefit 1]
• [Benefit 2]

**Be careful if**
• [Condition 1 (e.g., diabetes/PCOS/thyroid/acidity)] – [1 short reason]

**How to have it smartly**
• [1–2 tips on portion, timing, combination]

Always end with: \"This doesn’t replace advice from your doctor or dietitian.\""""
    
    try:
        response = model.generate_content(food_prompt)
        answer = response.text.strip()
        
        for chunk in split_message(answer, 4000):
            await update.message.reply_text(chunk)
    except Exception as e:
        logger.error(f"Error in food_command: {str(e)}", exc_info=True)
        await update.message.reply_text(
            "Sorry, I couldn't answer that food question right now. Please try again later."
        )

async def encyclopedia_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mini medical encyclopedia lookup for diseases, symptoms, tests, etc."""
    user_id = update.effective_user.id
    user_text = update.message.text or ""
    parts = user_text.split(" ", 1)
    
    if len(parts) == 1 or not parts[1].strip():
        await update.message.reply_text(
            "**Medical Encyclopedia**\n\n"
            "Use it like this:\n"
            "• `/encyclopedia diabetes`\n"
            "• `/encyclopedia fever in children`\n"
            "• `/encyclopedia MRI brain`\n\n"
            "I'll explain what it is, common symptoms, tests, treatment, and when to see a doctor in simple words."
        )
        return
    
    topic = parts[1].strip()
    lang = detect_language(topic)
    
    await update.message.chat.send_action(action="typing")
    
    # Try offline cache first (if present)
    cache_key = topic.lower()
    cached = HEALTH_WIKI_CACHE.get(cache_key)
    if cached:
        await update.message.reply_text(
            f"**{topic.title()}**\n\n{cached}"
        )
        return
    
    # Fallback to Gemini for live encyclopedia answer
    ency_prompt = f"""You are a friendly medical encyclopedia for 2025, speaking to non‑doctors.
Explain the topic below in simple words and keep the answer under 900 characters.

TOPIC: {topic}

Answer in this format using bullet points:

**What it is**
• [1–2 simple lines]

**Common symptoms**
• [Symptom 1]
• [Symptom 2]
• [Symptom 3]

**Tests**
• [Key test 1]
• [Key test 2]

**Treatment overview**
• [Very high‑level treatment info, no drug brand names if possible]

**Prevention / Self‑care**
• [Simple everyday tips]

**When to see a doctor**
• [Red flag 1]
• [Red flag 2]

Use clear, friendly language. Do NOT give very technical details or dosing instructions. Always remind them to consult a doctor for personal decisions."""
    
    try:
        response = model.generate_content(ency_prompt)
        text = response.text.strip()
        
        logger.info(f"Encyclopedia lookup for '{topic}' (user {user_id})")
        
        for chunk in split_message(text, 4000):
            await update.message.reply_text(chunk)
        
        await update.message.reply_text(
            "ℹ️ This is general health information, not a diagnosis. "
            "Always check with a doctor if you’re worried about your symptoms."
        )
    except Exception as e:
        logger.error(f"Error in encyclopedia_command: {str(e)}", exc_info=True)
        await update.message.reply_text(
            "Sorry, I couldn't fetch information right now. Please try again in a moment."
        )

async def emergency_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Activate emergency assistance mode"""
    user_id = update.effective_user.id
    emergency_users.add(user_id)
    users_waiting_for_hospital.add(user_id)  # Reuse hospital search once location is shared
    users_waiting_for_emergency_issue.add(user_id)

    # Reply keyboard to request GPS location
    location_keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton("Share my location", request_location=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )

    # Inline keyboard for emergency actions
    emergency_keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Call 112", url="tel:112"),
            InlineKeyboardButton("Call 108", url="tel:108")
        ],
        [
            InlineKeyboardButton("Chest pain", callback_data="emg_chest_pain"),
            InlineKeyboardButton("Asthma attack", callback_data="emg_asthma")
        ],
        [
            InlineKeyboardButton("Heavy bleeding", callback_data="emg_bleeding"),
            InlineKeyboardButton("Seizure", callback_data="emg_seizure")
        ],
        [
            InlineKeyboardButton("Burns", callback_data="emg_burns"),
            InlineKeyboardButton("Emergency contacts", callback_data="emg_contacts")
        ]
    ])

    await update.message.reply_text(
        "**Emergency mode ON**\n\n"
        "If this is life‑threatening, call your local emergency number **now**.\n\n"
        "1. Share your location so I can show nearby hospitals.\n"
        "2. Tap a first-aid topic or simply type what's happening (e.g., \"severe chest pain, 55 y/o\").\n"
        "3. I'll send a tailored first-aid kit checklist and keep you guided until help arrives.",
        reply_markup=location_keyboard
    )

    # Immediate emergency contacts
    await update.message.reply_text(
        "**Quick ambulance contacts**\n"
        "• 112 – Pan-India & EU emergency (voice/SMS).\n"
        "• 108 – Ambulance (India).\n"
        "• 102 – Medical transport (India).\n"
        "• 911 – USA/Canada; 999 – UK; 000 – Australia.\n\n"
        "Save the number that works in your region and call if symptoms worsen.",
    )

    await update.message.reply_text(
        "Choose an emergency option:",
        reply_markup=emergency_keyboard
    )

    # If we know the last shared location, proactively show hospitals
    last_location = None
    last_input = None
    if context and hasattr(context, "user_data"):
        last_location = context.user_data.get("last_location_query")
        last_input = context.user_data.get("last_location_input", last_location)
    
    if last_location:
        await update.message.chat.send_action(action="typing")
        try:
            info_text = await fetch_hospital_info_text(last_input or last_location, last_location)
            for chunk in split_message(info_text, 4000):
                await update.message.reply_text(chunk)
        except Exception as exc:
            logger.error(f"Error fetching stored hospital info: {exc}", exc_info=True)
            await update.message.reply_text(
                "I couldn't reuse the last known location for hospitals right now. "
                "Please share your current GPS location so I can refresh the list."
    )

async def handle_location_response(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle location response - ask Gemini for nearby hospitals"""
    user_id = update.effective_user.id
    
    # If user sent "help me" text, trigger emergency mode
    if update.message.text and "help me" in update.message.text.lower():
        await emergency_command(update, context)
        return
    
    waiting_hospital = user_id in users_waiting_for_hospital
    waiting_pharmacy = user_id in users_waiting_for_pharmacy
    waiting_emergency_issue = user_id in users_waiting_for_emergency_issue
    
    # If not waiting for any location-based feature or emergency detail, ignore
    if not (waiting_hospital or waiting_pharmacy or waiting_emergency_issue):
        return
    
    # Handle personalized emergency issue descriptions
    if waiting_emergency_issue and update.message.text:
        issue_text = update.message.text.strip()
        if looks_like_emergency_issue(issue_text):
            await send_personalized_first_aid(update.message, issue_text)
            users_waiting_for_emergency_issue.discard(user_id)
        return
    
    # Check if user shared GPS location
    if update.message.location:
        location = update.message.location
        lat = location.latitude
        lon = location.longitude
        user_input = f"Latitude: {lat}, Longitude: {lon}"
        location_text = f"your GPS location ({lat}, {lon})"
    else:
        user_input = update.message.text
        location_text = user_input
    
    await update.message.chat.send_action(action="typing")
    
    try:
        # Ask Gemini to provide nearby hospitals or pharmacies in a short, friendly format
        if waiting_pharmacy:
            # Pharmacy/price finder flow
            if not hasattr(context, "user_data"):
                context.user_data = {}
            medicine_name = context.user_data.get(f"pharmacy_medicine_{user_id}", "your medicine")
            
            pharmacy_prompt = f"""User location: "{user_input}". User is looking for the medicine: "{medicine_name}".
Show a SHORT, EASY-TO-READ list of nearby pharmacies and price information.

FORMAT (keep under 900 characters):

🏪 **Pharmacies near {location_text}**
• [Pharmacy 1] – [Area] – [Approx distance / walking time]
• [Pharmacy 2] – [Area] – [Approx distance / walking time]
• [Pharmacy 3] – [Area] – [Approx distance / walking time]

💊 **Price guide for {medicine_name}**
• Offline (nearby stores): ~[price range] for typical pack
• Online (Netmeds/1mg/PharmEasy): ~[price range] (prices may change)

🔁 **Cheaper equivalent (same salt)** (if applicable)
• [Generic name / brand] – ~[price] – short note on equivalence

⚠️ Please clearly mention that prices are approximate and must be checked on the actual website/store before buying."""
            
            response = model.generate_content(pharmacy_prompt)
            info_text = response.text
            
            logger.info(f"Pharmacy information provided for {location_text} and medicine {medicine_name}")
            
            # Clear pharmacy waiting state
            users_waiting_for_pharmacy.discard(user_id)
            if hasattr(context, "user_data"):
                context.user_data.pop(f"pharmacy_medicine_{user_id}", None)
        else:
            # Hospital finder flow
            info_text = await fetch_hospital_info_text(user_input, location_text)
            logger.info(f"Hospital information provided for {location_text}")
            users_waiting_for_hospital.discard(user_id)
            if context and hasattr(context, "user_data"):
                context.user_data["last_location_query"] = location_text
                context.user_data["last_location_input"] = user_input
        
        # Split long messages if needed
        chunks = split_message(info_text, 4000)
        
        for chunk in chunks:
            await update.message.reply_text(chunk)
        
        # Ask if user wants other features
        await update.message.reply_text(
            "\n━━━━━━━━━━━━━━━━━━\n"
            "🏥 **Other Features Available:**\n"
            "• /diet - Personalized diet plans\n"
            "• /food - Ask about specific foods\n"
            "• /encyclopedia - Quick health encyclopedia\n"
            "• /pharmacy - Find pharmacies & compare prices\n"
            "• /emergency - Quick emergency help\n"
            "• /updates - Official health advisories\n"
            "• /hospital - Find nearby hospitals\n"
            "• /vaccine - Get vaccination schedules\n"
            "• /reminder - Set medicine reminders\n"
            "• /tips - Get helpful tips\n"
            "• /medicines - Get medicine information\n"
            "• /report - Analyze medical reports\n"
            "• /medicine_scanner - Scan medicine strips\n"
            "• /prescription - Scan doctor prescriptions\n"
            "• /start - Start a new consultation\n"
            "• /cancel - End current consultation\n\n"
            "Would you like help with anything else? 💙"
        )
            
    except Exception as e:
        logger.error(f"Error in hospital search: {str(e)}", exc_info=True)
        await update.message.reply_text(
            f"❌ Sorry, I couldn't find hospital information right now: {str(e)}\n\n"
            "Please try:\n"
            "• Open Google Maps\n"
            "• Search 'hospitals near me'\n"
            "• Or call emergency services if urgent"
        )

async def handle_reminder_preferences(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Process user's reminder preferences and confirm setup"""
    user_id = update.effective_user.id
    user_input = update.message.text
    
    logger.info(f"User {user_id} reminder preferences: {user_input}")
    
    await update.message.chat.send_action(action="typing")
    
    # Parse the reminder preferences
    time_info = ""
    medicine_info = ""
    frequency_info = ""
    
    # Extract time information
    if "morning" in user_input.lower():
        time_info = "Morning"
    elif "afternoon" in user_input.lower():
        time_info = "Afternoon"
    elif "evening" in user_input.lower():
        time_info = "Evening"
    elif "night" in user_input.lower():
        time_info = "Night"
    elif "every" in user_input.lower() and "hour" in user_input.lower():
        time_info = user_input.lower()
    else:
        # Try to extract time like "8:00 AM" or "7:00 PM"
        import re
        time_match = re.search(r'\d{1,2}:\d{2}\s*(AM|PM|am|pm)', user_input)
        if time_match:
            time_info = time_match.group().upper()
    
    # Extract medicine information
    text_lower = user_input.lower()
    if "all medicines from my prescription" in text_lower or "all medicines from prescription" in text_lower:
        medicine_info = "All medicines from prescription"
    elif "all medicines" in text_lower:
        medicine_info = "All medicines from consultation"
    else:
        # Look for specific medicine names
        medicine_match = re.search(r'for\s+([^.]+)', text_lower)
        if medicine_match:
            medicine_info = medicine_match.group(1).strip()
    
    # Extract frequency information
    if "daily" in user_input.lower():
        frequency_info = "Daily"
    elif "every other day" in user_input.lower():
        frequency_info = "Every other day"
    elif "as needed" in user_input.lower():
        frequency_info = "As needed"
    elif "every" in user_input.lower() and "hour" in user_input.lower():
        frequency_info = user_input.lower()
    
    # Store reminder preferences
    if not hasattr(context, 'user_data'):
        context.user_data = {}
    
    reminder_payload = {
        'time': time_info,
        'medicine': medicine_info,
        'frequency': frequency_info,
        'original_input': user_input
    }
    
    # Attach structured prescription meds if requested and available
    if medicine_info == "All medicines from prescription":
        meds = prescription_schedules.get(user_id, [])
        reminder_payload['prescription_medicines'] = meds
    
    context.user_data[f'reminder_{user_id}'] = reminder_payload
    
    # Send confirmation
    await update.message.reply_text(
        "✅ **Reminder Setup Confirmed!**\n\n"
        f"⏰ **Time:** {time_info or 'Not specified'}\n"
        f"💊 **Medicine/Vaccine:** {medicine_info or 'Not specified'}\n"
        f"🔔 **Frequency:** {frequency_info or 'Not specified'}\n\n"
        "📝 **Your reminder plan is saved.**\n\n"
        "When you take a dose, type `/taken Medicine Name`.\n"
        "If you miss one, type `/missed Medicine Name`.\n"
        "Anytime, use `/adherence` to see how well you’re keeping up."
    )
    
    return ConversationHandler.END

async def mark_taken_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log that a dose was taken for adherence tracking"""
    user_id = update.effective_user.id
    text = update.message.text or ""
    parts = text.split(" ", 1)
    medicine = parts[1].strip() if len(parts) > 1 else "Unspecified medicine"

    events = adherence_log.setdefault(user_id, [])
    events.append({
        "timestamp": datetime.utcnow(),
        "medicine": medicine,
        "status": "taken"
    })

    await update.message.reply_text(
        f"Logged as taken: {medicine}\n\n"
        "Keep going! You can view your weekly progress with `/adherence`."
    )

async def mark_missed_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log that a dose was missed for adherence tracking"""
    user_id = update.effective_user.id
    text = update.message.text or ""
    parts = text.split(" ", 1)
    medicine = parts[1].strip() if len(parts) > 1 else "Unspecified medicine"

    events = adherence_log.setdefault(user_id, [])
    events.append({
        "timestamp": datetime.utcnow(),
        "medicine": medicine,
        "status": "missed"
    })

    await update.message.reply_text(
        f"Logged as missed: {medicine}\n\n"
        "Thanks for being honest—this helps me show you better patterns in `/adherence`."
    )

async def adherence_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Summarize last 7 days of adherence"""
    user_id = update.effective_user.id
    now = datetime.utcnow()
    events = adherence_log.get(user_id, [])

    last_week = [e for e in events if (now - e["timestamp"]).days < 7]
    if not last_week:
        await update.message.reply_text(
            "No adherence data yet.\n\n"
            "Use `/taken Medicine Name` and `/missed Medicine Name` for a week, "
            "then come back to see your report here."
        )
        return

    total = len(last_week)
    taken = sum(1 for e in last_week if e["status"] == "taken")
    missed = total - taken
    pct = round((taken / total) * 100, 1) if total else 0.0

    # Simple time-of-day bucket to find most missed time
    def bucket(dt_obj: datetime) -> str:
        h = dt_obj.hour
        if 5 <= h < 12:
            return "Morning"
        if 12 <= h < 17:
            return "Afternoon"
        if 17 <= h < 22:
            return "Evening"
        return "Night"

    missed_buckets = {}
    for e in last_week:
        if e["status"] == "missed":
            b = bucket(e["timestamp"])
            missed_buckets[b] = missed_buckets.get(b, 0) + 1

    if missed_buckets:
        most_missed_time = max(missed_buckets, key=missed_buckets.get)
    else:
        most_missed_time = "None – amazing consistency!"

    await update.message.reply_text(
        "📊 **Weekly Adherence Report (last 7 days)**\n\n"
        f"• Doses logged: {total}\n"
        f"• Taken: {taken}\n"
        f"• Missed: {missed}\n"
        f"• Adherence: {pct}%\n"
        f"• Most missed time of day: {most_missed_time}\n\n"
        "💡 **Simple improvements**\n"
        "• Try aligning doses with fixed routines (meals, brushing teeth).\n"
        "• Set phone alarms alongside these reminders.\n"
        "• Keep medicines where you can see them at the right time (but away from kids)."
    )

async def handle_vaccine_reminder_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Guide users to the reminder flow from vaccine results"""
    query = update.callback_query
    await query.answer()
    
    reminder_keyboard = ReplyKeyboardMarkup(
        [["/reminder"]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    
    await context.bot.send_message(
        chat_id=query.message.chat_id,
        text=(
            "⏰ Ready to set a vaccine reminder!\n\n"
            "Tap /reminder below and tell me something like:\n"
            "• \"COVID booster on 12 Jan at 9 AM\"\n"
            "• \"Flu shot reminder at 8 AM for 5 days\"\n\n"
            "I'll store the schedule for you."
        ),
        reply_markup=reminder_keyboard
    )

async def handle_emergency_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle first-aid info buttons in emergency mode"""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "emg_chest_pain":
        text = (
            "**Chest pain – first steps**\n\n"
            "• Call your local emergency number **immediately**.\n"
            "• Sit upright, loosen tight clothing, stay calm.\n"
            "• If prescribed, take your emergency heart medicine (e.g., nitroglycerin) as directed.\n"
            "• Do **not** drive yourself to the hospital.\n"
            "• If the person is unresponsive and not breathing, begin CPR if trained.\n\n"
            "**Quick kit check**\n"
            "• Prescribed nitroglycerin spray/tablet\n"
            "• Chewable aspirin (only if no allergy and doctor said it's safe)\n"
            "• BP/pulse monitor if available\n"
            "• Phone with emergency contacts and medical records\n\n"
            "**While waiting for ambulance**\n"
            "• Stay with the person and keep them talking.\n"
            "• Note onset time, medicines taken, and allergies.\n"
            "• Watch for breathing changes and be ready for CPR."
        )
    elif data == "emg_asthma":
        text = (
            "**Asthma attack – first steps**\n\n"
            "• Use your reliever inhaler (usually blue) – 2–4 puffs, as prescribed.\n"
            "• Sit upright, do not lie down.\n"
            "• If breathing is still hard after a few minutes, repeat puffs as per your action plan.\n"
            "• If no improvement or you cannot speak in full sentences, call emergency services.\n"
            "• Stay with the person until help arrives.\n\n"
            "**Quick kit check**\n"
            "• Reliever inhaler + spacer\n"
            "• Peak-flow meter (if available)\n"
            "• Prescribed steroid tablets (if doctor advised for emergencies)\n"
            "• Clean mask/face covering for calm breathing\n\n"
            "**While waiting for ambulance**\n"
            "• Take slow breaths in through nose, out through mouth.\n"
            "• Keep talking limited to conserve air.\n"
            "• Note trigger, medicine doses, and peak-flow readings for paramedics."
        )
    elif data == "emg_bleeding":
        text = (
            "**Severe bleeding – first steps**\n\n"
            "• Call emergency services if bleeding is heavy or spurting.\n"
            "• Apply firm pressure on the wound with a clean cloth or bandage.\n"
            "• Do not remove soaked cloths—add more layers on top.\n"
            "• Raise the injured area above heart level if possible.\n"
            "• Do **not** apply a tourniquet unless trained.\n\n"
            "**Quick kit check**\n"
            "• Sterile gauze / clean cloths\n"
            "• Elastic bandage or triangular bandage\n"
            "• Disposable gloves\n"
            "• Adhesive tape or safety pins\n\n"
            "**While waiting for ambulance**\n"
            "• Keep pressure constant; do not peek at the wound.\n"
            "• Monitor for signs of shock (clammy skin, rapid pulse).\n"
            "• Keep the person warm and still."
        )
    elif data == "emg_seizure":
        text = (
            "**Seizure – first steps**\n\n"
            "• Gently lay the person on their side to keep airway clear.\n"
            "• Remove nearby hard or sharp objects.\n"
            "• Do **not** put anything in their mouth.\n"
            "• Time the seizure – call emergency services if it lasts >5 minutes, repeats, or if injury occurs.\n"
            "• Stay with them until they are fully awake and oriented.\n\n"
            "**Quick kit check**\n"
            "• Soft padding (folded jacket/towel) for head\n"
            "• Disposable gloves\n"
            "• Timer/phone to record duration\n"
            "• Patient's rescue meds if prescribed (administer only as instructed)\n\n"
            "**While waiting for ambulance**\n"
            "• Loosen tight clothing and place something soft under head.\n"
            "• After seizure, check breathing and reassure calmly.\n"
            "• Note triggers, duration, injuries, and medicines for responders."
        )
    elif data == "emg_burns":
        text = (
            "**Burns – first steps**\n\n"
            "• Cool the burn under cool running water for at least 20 minutes.\n"
            "• Remove tight items (rings, watches) near the area before swelling starts.\n"
            "• Do **not** apply ice, butter, oil, or toothpaste.\n"
            "• Cover with a clean, non‑fluffy cloth or dressing.\n"
            "• Seek urgent care for large, deep, or facial burns, or if caused by chemicals/electricity.\n\n"
            "**Quick kit check**\n"
            "• Burn gel or hydrogel dressing\n"
            "• Non-stick sterile dressings\n"
            "• Clean wrap or cling film (for large but not face burns)\n"
            "• Pain relief prescribed by doctor\n\n"
            "**While waiting for ambulance**\n"
            "• Keep cooling if pain persists, but avoid hypothermia.\n"
            "• Elevate the burnt limb gently to reduce swelling.\n"
            "• Note cause, timing, and any chemicals involved."
        )
    elif data == "emg_contacts":
        text = (
            "**Emergency contacts (general guidance)**\n\n"
            "• 112 – General emergency number in many countries.\n"
            "• 108 – Ambulance (India).\n"
            "• 911 – Emergency (USA & some others).\n\n"
            "Please check and save the correct emergency number for **your country** in your phone.\n"
            "In any life‑threatening situation, call your local emergency services first.\n\n"
            "**Until responders arrive**\n"
            "• Stay on the line if dispatch asks for updates.\n"
            "• Unlock doors and keep lights on for paramedics.\n"
            "• Keep a first-aid kit and medical files near the entrance."
        )
    else:
        text = "If this is an emergency, call your local emergency number immediately."

    await query.edit_message_text(text)

async def cancel_diagnosis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel the diagnosis conversation"""
    user_id = update.effective_user.id
    user_consultations.pop(user_id, None)
    # Clear any diet or vaccine waiting states
    users_waiting_for_diet_info.discard(user_id)
    users_waiting_for_vaccine_info.discard(user_id)
    await update.message.reply_text("Diagnosis cancelled. Type /start to begin a new one.")
    return ConversationHandler.END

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


# Global command handlers - defined outside main for better accessibility
start_handler = CommandHandler("start", start)
info_handler = CommandHandler("info", info_command)
tips_handler = CommandHandler("tips", tips_command)
medicines_handler = CommandHandler("medicines", medicines_command)
taken_handler = CommandHandler("taken", mark_taken_command)
missed_handler = CommandHandler("missed", mark_missed_command)
adherence_handler = CommandHandler("adherence", adherence_command)
hospital_handler = CommandHandler("hospital", hospital_command)
emergency_handler = CommandHandler("emergency", emergency_command)
encyclopedia_handler = CommandHandler("encyclopedia", encyclopedia_command)
pharmacy_handler = CommandHandler("pharmacy", pharmacy_command)
updates_handler = CommandHandler("updates", updates_command)
diet_handler = CommandHandler("diet", diet_command)
food_handler = CommandHandler("food", food_command)
scan_handler = CommandHandler("scan", scan_command)
vaccine_handler = CommandHandler("vaccine", vaccine_command)
report_handler = CommandHandler("report", report_command)
medicine_scanner_handler = CommandHandler("medicine_scanner", medicine_scanner_command)
prescription_handler = CommandHandler("prescription", prescription_command)


def main():
    """Start the bot"""
    print("DEBUG: Starting bot initialization...")
    logger.info("Starting Medical Symptom Checker Bot...")
    
    print("DEBUG: Creating application...")
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # All command handlers are now defined globally above
    
    # Create conversation handler for diagnosis flow
    diagnosis_conv_handler = ConversationHandler(
        entry_points=[start_handler],
        states={
            ASKING_BASIC_INFO: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_basic_info)],
            ASKING_SYMPTOMS: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_initial_symptom)],
            ASKING_FOLLOWUP: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_followup_answer)],
            WAITING_FOR_VACCINE_INFO: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_vaccine_info)],
        },
        fallbacks=[CommandHandler("cancel", cancel_diagnosis)],
        per_message=False,
    )
    
    # Add health tracking handlers
    print("DEBUG: Adding health tracking handlers...")
    
    # Add medical report analysis handler for photos - will be managed by state
    # photo_handler = MessageHandler(filters.PHOTO, analyze_medical_report)
    
    # Add medicine analysis handler for photos - will be managed by state  
    # medicine_photo_handler = MessageHandler(filters.PHOTO, analyze_medicine)
    
    async def handle_photo_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Unified photo handler that routes to correct analysis based on user state"""
        user_id = update.effective_user.id
        state = user_states.get(user_id, None)
        
        if state == 'report':
            await analyze_medical_report(update, context)
        elif state == 'medicine':
            await analyze_medicine(update, context)
        elif state == 'prescription':
            await analyze_prescription_photo(update, context)
        elif state == 'scan':
            await analyze_image(update, context)
        else:
            # If no specific state, treat as general image analysis
            await analyze_image(update, context)
    
    photo_handler = MessageHandler(filters.PHOTO, handle_photo_upload)
    
    # Add image handler for direct image analysis (outside conversation)
    image_handler = MessageHandler(filters.PHOTO, analyze_image)
    
    # Add location response handler for hospital searches
    location_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, handle_location_response)
    
    # Add GPS location handler for hospital searches
    gps_location_handler = MessageHandler(filters.LOCATION, handle_location_response)
    
    # Add diet and vaccine message handlers BEFORE conversation handler to override it
    async def handle_diet_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle diet info only if user is waiting for it"""
        user_id = update.effective_user.id
        if user_id in users_waiting_for_diet_info:
            await handle_diet_info(update, context)
    
    async def handle_vaccine_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle vaccine info only if user is waiting for it"""
        user_id = update.effective_user.id
        if user_id in users_waiting_for_vaccine_info:
            await handle_vaccine_info(update, context)
    
    diet_message_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, handle_diet_message)
    vaccine_message_handler = MessageHandler(filters.TEXT & ~filters.COMMAND, handle_vaccine_message)
    
    # Add handlers in order of priority
    application.add_handler(diet_message_handler)  # Diet info - highest priority for waiting users
    application.add_handler(vaccine_message_handler)  # Vaccine info - high priority for waiting users
    application.add_handler(diagnosis_conv_handler)  # Diagnosis conversation (includes /start) - lower priority
    application.add_handler(hospital_handler)  # Hospital command first
    application.add_handler(emergency_handler)  # Emergency mode
    application.add_handler(encyclopedia_handler)  # Medical encyclopedia
    application.add_handler(pharmacy_handler)  # Pharmacy & price finder
    application.add_handler(updates_handler)  # Official health updates
    application.add_handler(diet_handler)  # Personalized diet plans
    application.add_handler(food_handler)  # Food checker
    application.add_handler(scan_handler)  # Quick image scan
    application.add_handler(info_handler)  # Bot information
    application.add_handler(vaccine_handler)  # Vaccine command
    application.add_handler(tips_handler)
    application.add_handler(medicines_handler)
    application.add_handler(reminder_conv_handler)
    for extra_handler in extra_reminder_handlers:
        application.add_handler(extra_handler)
    application.add_handler(taken_handler)
    application.add_handler(missed_handler)
    application.add_handler(adherence_handler)
    # conv_handler is not defined - removing this line
    print("DEBUG: Adding report handler...")
    application.add_handler(report_handler)
    application.add_handler(medicine_scanner_handler)
    application.add_handler(prescription_handler)
    report_callback_pattern = (
        "^(upload_photo|upload_document|report_type_blood|report_type_xray|"
        "report_type_lab|report_type_prescription|report_help|report_cancel)$"
    )
    medicine_callback_pattern = "^(scan_medicine|search_medicine_name|injection_info)$"
    
    application.add_handler(CallbackQueryHandler(handle_report_callback, pattern=report_callback_pattern))
    application.add_handler(CallbackQueryHandler(handle_medicine_scanner_callback, pattern=medicine_callback_pattern))
    application.add_handler(CallbackQueryHandler(handle_vaccine_reminder_callback, pattern="^vaccine_reminder$"))
    application.add_handler(CallbackQueryHandler(handle_emergency_callback, pattern="^emg_"))
    document_handler = MessageHandler(filters.Document.ALL, handle_document_upload)
    application.add_handler(photo_handler)
    application.add_handler(document_handler)
    application.add_handler(image_handler)
    application.add_handler(location_handler)  # Location responses for hospital
    application.add_handler(gps_location_handler)
    
    # Add vaccine info handler - must be AFTER location handler
    async def handle_vaccine_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle messages from users waiting for vaccine or diet info"""
        user_id = update.effective_user.id
        
        # Vaccine info flow
        if user_id in users_waiting_for_vaccine_info:
            users_waiting_for_vaccine_info.discard(user_id)
            await handle_vaccine_info(update, context)
            return
        
        # Diet info flow
        if user_id in users_waiting_for_diet_info:
            await handle_diet_info(update, context)
            return
        
        # Otherwise ignore
        return
    
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_vaccine_request))
    application.add_error_handler(error_handler)
    
    reminder_commands.init_reminders_on_startup(application)
    logger.info("Medical Symptom Checker Bot is running and ready!")
    print("Medical Symptom Checker Bot is running...")
    print("Waiting for messages...")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
