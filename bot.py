"""
Telegram Medical Quiz Bot
Handles user interactions, file processing, and quiz management
"""
import asyncio
import logging
import os
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode, PollType
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    PollAnswerHandler, ContextTypes, filters
)

from document_processor import DocumentProcessor
from question_generator import QuestionGenerator
from rate_limiter import RateLimiter
from database import Database

logger = logging.getLogger(__name__)

class MedicalQuizBot:
    def __init__(self, token: str):
        self.token = token
        self.app = Application.builder().token(token).build()
        self.document_processor = DocumentProcessor()
        self.question_generator = QuestionGenerator()
        self.rate_limiter = RateLimiter()
        self.db = Database()
        
        # User session data
        self.user_sessions: Dict[int, Dict] = {}
        
        self._setup_handlers()
    
    def _setup_handlers(self):
        """Setup bot command and message handlers"""
        self.app.add_handler(CommandHandler("start", self.start_command))
        self.app.add_handler(CommandHandler("help", self.help_command))
        self.app.add_handler(MessageHandler(filters.Document.ALL, self.handle_document))
        self.app.add_handler(CallbackQueryHandler(self.handle_callback))
        self.app.add_handler(PollAnswerHandler(self.handle_poll_answer))
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        user_id = update.effective_user.id
        
        welcome_message = """
🏥 **مرحباً بك في بوت الأسئلة الطبية الذكي!**

📚 **كيف يعمل البوت:**
• أرسل ملف PDF أو PowerPoint طبي
• اختر عدد الأسئلة المناسب
• أجب على الأسئلة التفاعلية
• احصل على نتيجتك النهائية

⚡ **حدود الاستخدام:**
• ملفين كل ساعة
• 5 ملفات كل 24 ساعة

🎯 **الأسئلة مخصصة لطلاب الطب وتعتمد على محتوى الملف الذي ترسله**

أرسل ملفك الآن لنبدأ! 📄
        """
        
        await update.message.reply_text(welcome_message, parse_mode=ParseMode.MARKDOWN)
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_text = """
🆘 **مساعدة البوت الطبي**

📝 **الملفات المدعومة:**
• PDF (.pdf)
• PowerPoint (.ppt, .pptx)

🎮 **كيفية الاستخدام:**
1. أرسل ملفك الطبي
2. انتظر معالجة الملف
3. اختر عدد الأسئلة
4. أجب على الأسئلة (5 في كل مرة)
5. اضغط "عرض المزيد" للمتابعة
6. احصل على نتيجتك النهائية

⚠️ **ملاحظات مهمة:**
• الأسئلة باللغة الإنجليزية
• 4 خيارات لكل سؤال
• متنوعة في الصعوبة
• مخصصة لطلاب الطب

للبدء من جديد، أرسل /start
        """
        
        await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)
    
    async def handle_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle document uploads"""
        user_id = update.effective_user.id
        
        # Check rate limits
        if not self.rate_limiter.can_upload(user_id):
            limits = self.rate_limiter.get_limits(user_id)
            await update.message.reply_text(
                f"⚠️ **تم تجاوز الحد المسموح!**\n\n"
                f"📊 **استخدامك الحالي:**\n"
                f"• آخر ساعة: {limits['hour_count']}/2 ملف\n"
                f"• آخر 24 ساعة: {limits['day_count']}/5 ملف\n\n"
                f"⏰ يمكنك رفع ملف جديد بعد: {limits['next_upload']}",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        # Record the upload
        self.rate_limiter.record_upload(user_id)
        
        # Reset user session for new file
        self.user_sessions[user_id] = {
            'questions': [],
            'current_batch': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'poll_to_question': {},
            'file_processed': False
        }
        
        document = update.message.document
        file_name = document.file_name.lower()
        
        # Check file type
        if not (file_name.endswith('.pdf') or file_name.endswith('.ppt') or file_name.endswith('.pptx')):
            await update.message.reply_text(
                "❌ **نوع الملف غير مدعوم!**\n\n"
                "📁 الملفات المدعومة: PDF, PPT, PPTX",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        # Start processing
        processing_msg = await update.message.reply_text("📥 جاري تحميل الملف...")
        
        try:
            # Download file
            file = await context.bot.get_file(document.file_id)
            file_path = f"temp_{user_id}_{document.file_name}"
            await file.download_to_drive(file_path)
            
            # Update status
            await processing_msg.edit_text("🔍 جاري معالجة الملف واستخراج المحتوى...")
            
            # Process document
            content = await self.document_processor.process_file(file_path)
            
            if not content or len(content.strip()) < 100:
                await processing_msg.edit_text(
                    "❌ **لا يمكن استخراج محتوى كافي من الملف**\n\n"
                    "تأكد من أن الملف يحتوي على نص قابل للقراءة"
                )
                return
            
            # Update status
            await processing_msg.edit_text("🤖 جاري إنشاء الأسئلة بالذكاء الصناعي...")
            
            # Estimate question count based on content length
            content_length = len(content)
            if content_length < 1000:
                min_q, max_q = 5, 10
            elif content_length < 3000:
                min_q, max_q = 5, 15
            elif content_length < 5000:
                min_q, max_q = 5, 25
            elif content_length < 10000:
                min_q, max_q = 5, 35
            else:
                min_q, max_q = 5, 50
            
            # Generate questions
            questions = await self.question_generator.generate_questions(content, max_q)
            
            if not questions:
                await processing_msg.edit_text(
                    "❌ **فشل في إنشاء الأسئلة**\n\n"
                    "حاول مرة أخرى أو استخدم ملف آخر"
                )
                return
            
            # Store questions in session
            self.user_sessions[user_id]['questions'] = questions
            self.user_sessions[user_id]['file_processed'] = True
            
            # Update status
            await processing_msg.edit_text(f"✅ تم إنشاء {len(questions)} سؤال بنجاح!")
            
            await asyncio.sleep(1)
            
            # Show question count selection
            await self.show_question_count_selection(update.effective_chat.id, context, min_q, len(questions))
            
            # Clean up temporary file
            if os.path.exists(file_path):
                os.remove(file_path)
                
        except Exception as e:
            logger.error(f"Error processing document: {e}")
            await processing_msg.edit_text(
                "❌ **حدث خطأ أثناء معالجة الملف**\n\n"
                "حاول مرة أخرى أو استخدم ملف آخر"
            )
    
    async def show_question_count_selection(self, chat_id: int, context: ContextTypes.DEFAULT_TYPE, min_count: int, max_count: int):
        """Show question count selection buttons"""
        keyboard = []
        
        # Create buttons for different question counts
        step = max(1, (max_count - min_count) // 6)  # Max 6 buttons
        counts = list(range(min_count, max_count + 1, step))
        if max_count not in counts:
            counts.append(max_count)
        
        # Arrange buttons in rows of 3
        for i in range(0, len(counts), 3):
            row = []
            for count in counts[i:i+3]:
                row.append(InlineKeyboardButton(f"{count} سؤال", callback_data=f"questions_{count}"))
            keyboard.append(row)
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await context.bot.send_message(
            chat_id,
            f"🎯 **اختر عدد الأسئلة التي تريدها:**\n\n"
            f"📊 المتاح: من {min_count} إلى {max_count} سؤال\n"
            f"🎮 ستظهر الأسئلة على شكل استطلاعات تفاعلية",
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle callback queries from inline buttons"""
        query = update.callback_query
        await query.answer()
        
        user_id = query.from_user.id
        data = query.data
        
        if data.startswith("questions_"):
            # User selected question count
            count = int(data.split("_")[1])
            
            if user_id not in self.user_sessions or not self.user_sessions[user_id]['file_processed']:
                await query.edit_message_text("❌ لم يتم العثور على ملف معالج. أرسل ملفاً جديداً.")
                return
            
            # Prepare quiz
            questions = self.user_sessions[user_id]['questions'][:count]
            self.user_sessions[user_id]['questions'] = questions
            self.user_sessions[user_id]['total_questions'] = len(questions)
            self.user_sessions[user_id]['current_batch'] = 0
            self.user_sessions[user_id]['correct_answers'] = 0
            
            await query.edit_message_text("🎮 سأرسل لك الأسئلة كاستطلاعات تفاعلية. ابدأ الاختبار الآن!")
            
            await asyncio.sleep(1)
            await query.message.reply_text("Goooo...")
            
            # Start sending questions
            await self.send_question_batch(query.message.chat_id, context, user_id)
        
        elif data.startswith("more_questions"):
            # User wants more questions
            await self.send_question_batch(query.message.chat_id, context, user_id)
            await query.edit_message_text("📝 **المزيد من الأسئلة قادمة...**")
        
        elif data.startswith("finish_quiz"):
            # User finished quiz
            await self.show_final_results(query.message.chat_id, context, user_id)
            await query.edit_message_text("🏁 **انتهى الاختبار!**")
    
    async def send_question_batch(self, chat_id: int, context: ContextTypes.DEFAULT_TYPE, user_id: int):
        """Send a batch of 5 questions"""
        if user_id not in self.user_sessions:
            return
        
        session = self.user_sessions[user_id]
        questions = session['questions']
        current_batch = session['current_batch']
        
        start_idx = current_batch * 5
        end_idx = min(start_idx + 5, len(questions))
        
        if start_idx >= len(questions):
            return
        
        # Send questions in current batch
        for i in range(start_idx, end_idx):
            question_data = questions[i]
            
            # Create poll
            poll_msg = await context.bot.send_poll(
                chat_id=chat_id,
                question=question_data['question'],
                options=question_data['options'],
                type=PollType.QUIZ,
                correct_option_id=question_data['correct_answer'],
                explanation=question_data.get('explanation', ''),
                is_anonymous=True
            )
            
            # Store poll mapping
            session['poll_to_question'][poll_msg.poll.id] = {
                'question_index': i,
                'correct_answer': question_data['correct_answer']
            }
        
        # Update batch counter
        session['current_batch'] += 1
        
        # Send continuation button or finish button
        remaining = len(questions) - end_idx
        if remaining > 0:
            keyboard = [[InlineKeyboardButton(f"عرض المزيد ({remaining} سؤال متبقي)", callback_data="more_questions")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await context.bot.send_message(
                chat_id,
                f"📊 **انتهيت من {end_idx} من {len(questions)} سؤال**\n\n"
                f"🔄 اضغط الزر أدناه لعرض المزيد من الأسئلة",
                reply_markup=reply_markup,
                parse_mode=ParseMode.MARKDOWN
            )
        else:
            # All questions sent, show finish button
            keyboard = [[InlineKeyboardButton("انهاء الاختبار وعرض النتيجة", callback_data="finish_quiz")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await context.bot.send_message(
                chat_id,
                f"🏁 **انتهيت من جميع الأسئلة!**\n\n"
                f"📝 المجموع: {len(questions)} سؤال\n"
                f"🔄 اضغط الزر لعرض النتيجة النهائية",
                reply_markup=reply_markup,
                parse_mode=ParseMode.MARKDOWN
            )
    
    async def handle_poll_answer(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle poll answers"""
        user_id = update.effective_user.id
        poll_answer = update.poll_answer
        
        if user_id not in self.user_sessions:
            return
        
        session = self.user_sessions[user_id]
        poll_id = poll_answer.poll_id
        
        if poll_id in session['poll_to_question']:
            question_info = session['poll_to_question'][poll_id]
            correct_answer = question_info['correct_answer']
            user_answer = poll_answer.option_ids[0] if poll_answer.option_ids else -1
            
            if user_answer == correct_answer:
                session['correct_answers'] += 1
    
    async def show_final_results(self, chat_id: int, context: ContextTypes.DEFAULT_TYPE, user_id: int):
        """Show final quiz results"""
        if user_id not in self.user_sessions:
            return
        
        session = self.user_sessions[user_id]
        total = session['total_questions']
        correct = session['correct_answers']
        percentage = (correct / total * 100) if total > 0 else 0
        
        # Determine performance level
        if percentage >= 90:
            level = "ممتاز! 🌟"
            emoji = "🏆"
        elif percentage >= 80:
            level = "جيد جداً! 👏"
            emoji = "🥇"
        elif percentage >= 70:
            level = "جيد! 👍"
            emoji = "🥈"
        elif percentage >= 60:
            level = "مقبول 📚"
            emoji = "🥉"
        else:
            level = "يحتاج تحسين 💪"
            emoji = "📖"
        
        result_message = f"""
{emoji} **النتيجة النهائية**

📊 **الإحصائيات:**
• أجبت على: {correct} سؤال من {total}
• النسبة المئوية: {percentage:.1f}%
• التقييم: {level}

🎯 **ملاحظة:** انتهينا من جميع الأسئلة!

📚 لبدء اختبار جديد، أرسل ملفاً آخر
        """
        
        await context.bot.send_message(
            chat_id,
            result_message,
            parse_mode=ParseMode.MARKDOWN
        )
        
        # Clear session
        if user_id in self.user_sessions:
            del self.user_sessions[user_id]
    
    async def run(self):
        """Start the bot"""
        await self.app.initialize()
        await self.app.start()
        
        # Start polling for updates
        await self.app.updater.start_polling()
        
        logger.info("Bot is running...")
        
        try:
            # Keep the bot running
            import signal
            loop = asyncio.get_event_loop()
            
            def signal_handler():
                logger.info("Received exit signal")
                loop.stop()
            
            # Handle shutdown signals
            for sig in [signal.SIGTERM, signal.SIGINT]:
                loop.add_signal_handler(sig, signal_handler)
            
            # Run forever
            await asyncio.Event().wait()
            
        except (KeyboardInterrupt, SystemExit):
            logger.info("Bot stopped")
        finally:
            await self.app.updater.stop()
            await self.app.stop()
            await self.app.shutdown()
