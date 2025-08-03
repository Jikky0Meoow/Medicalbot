"""
Configuration settings for the Medical Quiz Bot
"""
import os

class Config:
    """Bot configuration settings"""
    
    # Bot settings
    TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '7845063416:AAHkMmQX-wqfn73EMajCj9_USGVzCoXBfNk')
    
    # Google Gemini settings  
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', 'your-gemini-api-key-here')
    GEMINI_MODEL = 'gemini-2.5-flash'  # Free Google Gemini model
    
    # Rate limiting
    HOURLY_UPLOAD_LIMIT = 2
    DAILY_UPLOAD_LIMIT = 5
    
    # File processing
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    SUPPORTED_FORMATS = ['.pdf', '.ppt', '.pptx']
    MAX_CONTENT_LENGTH = 50000  # characters
    
    # Question generation
    MAX_QUESTIONS_PER_REQUEST = 10
    MAX_TOKENS_PER_REQUEST = 4000
    DEFAULT_TEMPERATURE = 0.7
    
    # Quiz settings
    QUESTIONS_PER_BATCH = 5
    MIN_QUESTIONS = 5
    MAX_QUESTIONS = 50
    
    # Database
    DATABASE_PATH = os.getenv('DATABASE_PATH', 'quiz_bot.db')
    
    # Logging
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    
    # Cleanup settings
    CLEANUP_INTERVAL_HOURS = 24
    DATA_RETENTION_DAYS = 30
    
    @classmethod
    def validate(cls):
        """Validate configuration settings"""
        errors = []
        
        if not cls.TELEGRAM_BOT_TOKEN or cls.TELEGRAM_BOT_TOKEN == 'your-bot-token-here':
            errors.append("TELEGRAM_BOT_TOKEN is required")
        
        if not cls.GEMINI_API_KEY or cls.GEMINI_API_KEY == 'your-gemini-api-key-here':
            errors.append("GEMINI_API_KEY is required")
        
        if cls.HOURLY_UPLOAD_LIMIT <= 0:
            errors.append("HOURLY_UPLOAD_LIMIT must be positive")
        
        if cls.DAILY_UPLOAD_LIMIT <= 0:
            errors.append("DAILY_UPLOAD_LIMIT must be positive")
        
        if cls.MIN_QUESTIONS <= 0 or cls.MAX_QUESTIONS <= cls.MIN_QUESTIONS:
            errors.append("Invalid question count limits")
        
        return errors

# Environment-specific configurations
class DevelopmentConfig(Config):
    """Development environment configuration"""
    LOG_LEVEL = 'DEBUG'
    DATA_RETENTION_DAYS = 7

class ProductionConfig(Config):
    """Production environment configuration"""
    LOG_LEVEL = 'INFO'
    DATA_RETENTION_DAYS = 30

# Select configuration based on environment
ENV = os.getenv('ENVIRONMENT', 'development').lower()

if ENV == 'production':
    config = ProductionConfig
else:
    config = DevelopmentConfig
