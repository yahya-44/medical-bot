import os
import io
import asyncio
import pdfplumber
import pytesseract
from PIL import Image
from gtts import gTTS
from telegram import Update, ReplyKeyboardMarkup, constants
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from deep_translator import GoogleTranslator

# --- إعدادات المسارات والتوكن ---
TOKEN = "8747200791:AAHitTbsa_2KcDZ02lgLMirtABW5jqD02HU"
# مسار محرك Tesseract (تأكد من صحة المسار بعد تثبيت البرنامج)
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# --- القاموس الطبي للنطق ---
MEDICAL_PHONETIC = {
    "anatomy": "أناتومي", "physiology": "فيزيولوجي", "pathology": "باثولوجي",
    "treatment": "تريتمنت", "diagnosis": "دياجنوسيز", "chronic": "كرونيك",
    "acute": "أكيوت", "surgery": "سيرجري", "patient": "بيشنت"
}

def get_phonetic_arabic(text):
    words = text.lower().split()
    return " ".join([MEDICAL_PHONETIC.get(w, w) for w in words[:15]])

# --- الواجهة ---
MAIN_MENU = [
    ["🎯 ترجمة طبية فقط"],
    ["📖 ترجمة مختلطة (سطر بسطر)"],
    ["✍️ مختلطة + نطق مكتوب بالعربي"],
    ["🔊 مختلطة + نطق صوتي (سطر بسطر)"]
]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply_markup = ReplyKeyboardMarkup(MAIN_MENU, resize_keyboard=True)
    await update.message.reply_text(
        "🏥 **مرحباً بك في Deep Medical AI v3.0**\n\n"
        "أقوى بوت ترجمة طبية (PDF، صور، نصوص) بمستوى الجامعات.\n"
        "اختر النمط ثم أرسل ما تريد معالجته:"
        "تم عمل هذا البوت من قبل yahya33",
        reply_markup=reply_markup, parse_mode='Markdown'
    )

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    
    # اختيار النمط
    if text in [item for sublist in MAIN_MENU for item in sublist]:
        context.user_data['mode'] = text
        await update.message.reply_text(f"✅ تم تفعيل: {text}")
        return

    mode = context.user_data.get('mode')
    if not mode:
        await update.message.reply_text("⚠️ من فضلك اختر نمط الترجمة من الأزرار أولاً!")
        return

    await process_engine(update, context, text, "text")

async def process_engine(update: Update, context: ContextTypes.DEFAULT_TYPE, data, data_type):
    mode = context.user_data.get('mode')
    translator = GoogleTranslator(source='en', target='ar')
    
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=constants.ChatAction.TYPING)
    
    try:
        raw_text = ""
        if data_type == "text":
            raw_text = data
        elif data_type == "photo":
            raw_text = pytesseract.image_to_string(Image.open(data))
        elif data_type == "pdf":
            with pdfplumber.open(data) as pdf:
                # معالجة أول 5 صفحات فقط لضمان السرعة
                raw_text = "\n".join([p.extract_text() for p in pdf.pages[:5] if p.extract_text()])

        if not raw_text.strip():
            await update.message.reply_text("❌ لم يتم العثور على نص واضح!")
            return

        # تقسيم النص إلى فقرات أو جمل
        lines = [l.strip() for l in raw_text.split('.') if len(l.strip()) > 5]

        for line in lines[:15]: # معالجة 15 جملة كحد أقصى لكل طلب لضمان السرعة
            translation = translator.translate(line)
            
            if mode == "🎯 ترجمة طبية فقط":
                await update.message.reply_text(f"✅ {translation}")
            
            elif mode == "📖 ترجمة مختلطة (سطر بسطر)":
                await update.message.reply_text(f"🔵 {line}\n🟢 {translation}")
            
            elif mode == "✍️ مختلطة + نطق مكتوب بالعربي":
                phonetic = get_phonetic_arabic(line)
                await update.message.reply_text(f"🔵 {line}\n🟢 {translation}\n🗣️ نطق: {phonetic}")
            
            elif mode == "🔊 مختلطة + نطق صوتي (سطر بسطر)":
                await update.message.reply_text(f"🔵 {line}\n🟢 {translation}")
                tts = gTTS(text=line, lang='en')
                v_io = io.BytesIO()
                tts.write_to_fp(v_io)
                v_io.seek(0)
                await update.message.reply_voice(voice=v_io)
            
            await asyncio.sleep(0.3) # سرعة معالجة عالية مع حماية من الحظر

    except Exception as e:
        await update.message.reply_text(f"⚠️ خطأ: {str(e)}")

# --- معالجة الصور والملفات ---
async def handle_docs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = await context.bot.get_file(update.message.document.file_id)
    path = f"file_{update.effective_user.id}.pdf"
    await file.download_to_drive(path)
    await update.message.reply_text("⏳ جاري تحليل ملف PDF الطبي...")
    await process_engine(update, context, path, "pdf")
    if os.path.exists(path): os.remove(path)

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    photo = await update.message.photo[-1].get_file()
    path = f"img_{update.effective_user.id}.jpg"
    await photo.download_to_drive(path)
    await update.message.reply_text("⏳ جاري قراءة الصورة طبياً...")
    await process_engine(update, context, path, "photo")
    if os.path.exists(path): os.remove(path)

# --- التشغيل ---
if __name__ == '__main__':
    print("--- البوت بدأ العمل الآن (Deep Medical AI) ---")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.Document.PDF, handle_docs))
    app.run_polling()