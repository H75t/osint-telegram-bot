import os
import random
import requests
import feedparser
from datetime import datetime, time
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Updater, CommandHandler, CallbackQueryHandler

# 1. تحميل الإعدادات الأمنية
load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()

# 2. نظام الذاكرة لعدم تكرار الأخبار (Anti-Spam)
MEMORY_FILE = "posted_news.txt"
if not os.path.exists(MEMORY_FILE):
    open(MEMORY_FILE, "w").close()

def load_memory():
    with open(MEMORY_FILE, "r") as f:
        return set(f.read().splitlines())

def save_to_memory(link):
    with open(MEMORY_FILE, "a") as f:
        f.write(link + "\n")

# 3. مصفوفة الرادار (OSINT Sources)
# وضعنا هنا نخبة المواقع العالمية، يمكنك إضافة أي رابط RSS تريده مستقبلاً
RSS_FEEDS = [
    "https://feeds.feedburner.com/TheHackersNews",               # أمن سيبراني (The Hacker News)
    "https://www.bleepingcomputer.com/feed/",                    # أمن سيبراني واختراقات (Bleeping Computer)
    "https://techcrunch.com/category/artificial-intelligence/feed/", # ذكاء اصطناعي (TechCrunch)
    "https://dev.to/feed",                                       # برمجة وأدوات المطورين (DEV Community)
    "https://www.zdnet.com/topic/artificial-intelligence/rss.xml" # تحديثات تقنية و AI (ZDNet)
]

WEEKLY_PLAN = {
    0: ("الاثنين", "تحديد أهداف الأسبوع وترتيب الأولويات."),
    1: ("الثلاثاء", "جمع المصادر وتحليل البيانات المفتوحة (OSINT)."),
    2: ("الأربعاء", "تنفيذ التحقق المتقاطع وتنظيف النتائج."),
    3: ("الخميس", "إعداد ملخصات واضحة وقابلة للنشر."),
    4: ("الجمعة", "مراجعة الإنجاز الأسبوعي وتحديث خطة التحسين."),
    5: ("السبت", "تعلّم أداة جديدة وتوسيع مصادر المتابعة."),
    6: ("الأحد", "تجهيز خطة الأسبوع القادم وجدولة المهام."),
}

def build_weekly_plan_message(target_datetime=None):
    target_datetime = target_datetime or datetime.utcnow()
    day_name, day_plan = WEEKLY_PLAN[target_datetime.weekday()]
    return f"📅 خطة اليوم ({day_name}):\n{day_plan}"

# 4. صياغة الخبر عبر محرك Flash
def rewrite_news_with_gemini(title, summary, link):
    if not GEMINI_API_KEY:
        print("⚠️ لم يتم ضبط GEMINI_API_KEY، سيتم تخطي إعادة الصياغة بالذكاء الاصطناعي.")
        return None

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    
    prompt = f"""
    أنت محرر تقني محترف في قناة تليجرام.
    إليك خبر تقني جديد:
    العنوان: {title}
    التفاصيل: {summary[:600]}
    الرابط: {link}
    
    المطلوب: أعد صياغة هذا الخبر باللغة العربية بأسلوب جذاب ومختصر ومثير للاهتمام. 
    استخدم إيموجيز مناسبة تعبر عن التقنية أو الاختراق أو الذكاء الاصطناعي.
    في نهاية المنشور، ضع 3 إلى 5 هاشتاقات قوية (مثل: #أمن_سيبراني #ذكاء_اصطناعي #برمجة #تقنية).
    يجب أن يتضمن المنشور رابط الخبر الأصلي في النهاية تحت عبارة "🔗 المصدر:".
    لا تكتب أي مقدمات مثل "إليك الصياغة"، أعطني المنشور جاهزاً للنسخ واللصق فوراً.
    """
    
    data = {"contents": [{"parts": [{"text": prompt}]}]}
    try:
        response = requests.post(url, headers={'Content-Type': 'application/json'}, json=data)
        response.raise_for_status()
        return response.json()['candidates'][0]['content']['parts'][0]['text']
    except Exception as e:
        print(f"🚨 خطأ في صياغة الذكاء الاصطناعي: {e}")
        return None

# 5. محرك البحث الآلي عن الأخبار عبر مصفوفة المصادر
def fetch_and_post_news(context):
    memory = load_memory()
    
    # نقوم بخلط المصادر عشوائياً لكي لا يكون هناك احتكار لموقع معين
    random.shuffle(RSS_FEEDS)
    
    news_found = False
    
    for rss_url in RSS_FEEDS:
        print(f"📡 جاري مسح الرادار للمصدر: {rss_url[:30]}...")
        feed = feedparser.parse(rss_url)
        
        # نبحث في أول 5 أخبار من هذا المصدر
        for entry in feed.entries[:5]: 
            if entry.link not in memory:
                print(f"🎯 تم التقاط هدف (خبر جديد): {entry.title}")
                formatted_post = rewrite_news_with_gemini(entry.title, getattr(entry, 'summary', ''), entry.link)
                
                if formatted_post:
                    try:
                        context.bot.send_message(chat_id=CHANNEL_ID, text=formatted_post)
                        save_to_memory(entry.link)
                        print("✅ تم إطلاق الخبر للقناة بنجاح!")
                        news_found = True
                        break # ننشر خبراً واحداً فقط في كل دورة لتجنب الـ Spam
                    except Exception as e:
                        print(f"❌ خطأ في الإرسال للقناة: {e}")
                        
        if news_found:
            break # إذا وجدنا خبراً ونشرناه، نوقف المسح حتى الدورة القادمة
            
    if not news_found:
        print("⏸️ الرادار لم يرصد أي أخبار جديدة في جميع المصادر. سأنتظر الدورة القادمة.")

def post_daily_weekly_plan(context):
    try:
        context.bot.send_message(chat_id=CHANNEL_ID, text=build_weekly_plan_message())
        print("✅ تم إرسال خطة اليوم الأسبوعية للقناة.")
    except Exception as e:
        print(f"❌ خطأ في إرسال خطة اليوم الأسبوعية: {e}")

# 6. واجهة التحكم (C2)
def start(update, context):
    keyboard = [
        [InlineKeyboardButton("📰 جلب أحدث خبر الآن (مسح شامل)", callback_data='fetch_now')],
        [InlineKeyboardButton("⚙️ فحص حالة الرادار ومصفوفة المصادر", callback_data='status')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    update.message.reply_text('أهلاً سيدي المبرمج. الرادار التكتيكي (OSINT) يعمل. النظام يراقب الآن 5 مصادر عالمية كبرى للتقنية. الأزرار جاهزة:', reply_markup=reply_markup)

def button_handler(update, context):
    query = update.callback_query
    query.answer()
    
    if query.data == 'fetch_now':
        query.edit_message_text(text="⏳ جاري عمل مسح شامل (Full Scan) لجميع مصادر الأخبار وطبخ المحتوى بـ Gemini... لحظات.")
        fetch_and_post_news(context)
        context.bot.send_message(chat_id=query.message.chat_id, text="✅ تمت العملية! إذا كان هناك خبر جديد، فهو الآن في القناة.")
    elif query.data == 'status':
        sources_count = len(RSS_FEEDS)
        query.edit_message_text(text=f"🟢 الرادار يعمل باستقرار.\nعدد المصادر المراقبة: {sources_count}\nالتخصصات: أمن سيبراني، ذكاء اصطناعي، وبرمجة.\nالتردد: كل 3 ساعات.")

def main():
    updater = Updater(TOKEN, use_context=True)
    dp = updater.dispatcher

    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CallbackQueryHandler(button_handler))

    # الأتمتة: تشغيل المحرك كل ساعتين ونصف (9000 ثانية) للحفاظ على تدفق ممتاز
    job_queue = updater.job_queue
    job_queue.run_repeating(fetch_and_post_news, interval=9000, first=10)
    # التوقيت هنا حسب المنطقة الزمنية الافتراضية للبوت (UTC ما لم يتم ضبطها صراحة)
    job_queue.run_daily(post_daily_weekly_plan, time=time(hour=8, minute=0))

    print("🚀 محرك الذكاء الاصطناعي الشامل يعمل الآن... بانتظار إشارتك!")
    updater.start_polling()
    updater.idle()

if __name__ == '__main__':
    main()
