"""
Simple database layer using SQLite for storing user data and quiz results
"""
import sqlite3
import logging
import json
import os
from typing import Dict, List, Optional, Any
from datetime import datetime

logger = logging.getLogger(__name__)

class Database:
    """Simple SQLite database for storing user sessions and quiz results"""
    
    def __init__(self, db_path: str = "quiz_bot.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database tables"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Users table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        user_id INTEGER PRIMARY KEY,
                        username TEXT,
                        first_name TEXT,
                        last_name TEXT,
                        language_code TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Quiz sessions table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS quiz_sessions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        file_name TEXT,
                        file_type TEXT,
                        total_questions INTEGER,
                        correct_answers INTEGER,
                        completion_percentage REAL,
                        started_at TIMESTAMP,
                        completed_at TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users (user_id)
                    )
                """)
                
                # File uploads table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS file_uploads (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        file_name TEXT,
                        file_size INTEGER,
                        file_type TEXT,
                        processed_successfully BOOLEAN,
                        questions_generated INTEGER,
                        upload_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users (user_id)
                    )
                """)
                
                # Usage statistics table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS usage_stats (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        action_type TEXT,
                        action_data TEXT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users (user_id)
                    )
                """)
                
                conn.commit()
                logger.info("Database initialized successfully")
                
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
    
    def add_or_update_user(self, user_data: Dict[str, Any]) -> bool:
        """Add or update user information"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT OR REPLACE INTO users 
                    (user_id, username, first_name, last_name, language_code, last_active)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    user_data.get('id'),
                    user_data.get('username'),
                    user_data.get('first_name'),
                    user_data.get('last_name'),
                    user_data.get('language_code'),
                    datetime.now()
                ))
                
                conn.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error adding/updating user: {e}")
            return False
    
    def record_file_upload(self, user_id: int, file_info: Dict[str, Any]) -> Optional[int]:
        """Record a file upload"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT INTO file_uploads 
                    (user_id, file_name, file_size, file_type, processed_successfully, questions_generated)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    user_id,
                    file_info.get('file_name'),
                    file_info.get('file_size', 0),
                    file_info.get('file_type'),
                    file_info.get('processed_successfully', False),
                    file_info.get('questions_generated', 0)
                ))
                
                conn.commit()
                return cursor.lastrowid
                
        except Exception as e:
            logger.error(f"Error recording file upload: {e}")
            return None
    
    def start_quiz_session(self, user_id: int, file_name: str, total_questions: int) -> Optional[int]:
        """Start a new quiz session"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT INTO quiz_sessions 
                    (user_id, file_name, total_questions, started_at)
                    VALUES (?, ?, ?, ?)
                """, (
                    user_id,
                    file_name,
                    total_questions,
                    datetime.now()
                ))
                
                conn.commit()
                return cursor.lastrowid
                
        except Exception as e:
            logger.error(f"Error starting quiz session: {e}")
            return None
    
    def complete_quiz_session(self, session_id: int, correct_answers: int) -> bool:
        """Complete a quiz session with results"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Get total questions for percentage calculation
                cursor.execute("SELECT total_questions FROM quiz_sessions WHERE id = ?", (session_id,))
                result = cursor.fetchone()
                
                if not result:
                    logger.error(f"Quiz session {session_id} not found")
                    return False
                
                total_questions = result[0]
                completion_percentage = (correct_answers / total_questions * 100) if total_questions > 0 else 0
                
                cursor.execute("""
                    UPDATE quiz_sessions 
                    SET correct_answers = ?, completion_percentage = ?, completed_at = ?
                    WHERE id = ?
                """, (
                    correct_answers,
                    completion_percentage,
                    datetime.now(),
                    session_id
                ))
                
                conn.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error completing quiz session: {e}")
            return False
    
    def get_user_stats(self, user_id: int) -> Dict[str, Any]:
        """Get statistics for a user"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Quiz statistics
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total_quizzes,
                        AVG(completion_percentage) as avg_score,
                        SUM(total_questions) as total_questions_answered,
                        SUM(correct_answers) as total_correct_answers
                    FROM quiz_sessions 
                    WHERE user_id = ? AND completed_at IS NOT NULL
                """, (user_id,))
                
                quiz_stats = cursor.fetchone()
                
                # File upload statistics
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total_uploads,
                        SUM(CASE WHEN processed_successfully = 1 THEN 1 ELSE 0 END) as successful_uploads,
                        SUM(questions_generated) as total_questions_generated
                    FROM file_uploads 
                    WHERE user_id = ?
                """, (user_id,))
                
                upload_stats = cursor.fetchone()
                
                return {
                    'total_quizzes': quiz_stats[0] if quiz_stats[0] else 0,
                    'average_score': round(quiz_stats[1], 1) if quiz_stats[1] else 0,
                    'total_questions_answered': quiz_stats[2] if quiz_stats[2] else 0,
                    'total_correct_answers': quiz_stats[3] if quiz_stats[3] else 0,
                    'total_uploads': upload_stats[0] if upload_stats[0] else 0,
                    'successful_uploads': upload_stats[1] if upload_stats[1] else 0,
                    'total_questions_generated': upload_stats[2] if upload_stats[2] else 0
                }
                
        except Exception as e:
            logger.error(f"Error getting user stats: {e}")
            return {}
    
    def log_action(self, user_id: int, action_type: str, action_data: Any = None) -> bool:
        """Log user action for analytics"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                data_json = json.dumps(action_data) if action_data else None
                
                cursor.execute("""
                    INSERT INTO usage_stats (user_id, action_type, action_data)
                    VALUES (?, ?, ?)
                """, (user_id, action_type, data_json))
                
                conn.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error logging action: {e}")
            return False
    
    def get_global_stats(self) -> Dict[str, Any]:
        """Get global usage statistics"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # User statistics
                cursor.execute("SELECT COUNT(*) FROM users")
                total_users = cursor.fetchone()[0]
                
                # Quiz statistics
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total_quizzes,
                        AVG(completion_percentage) as avg_score,
                        SUM(total_questions) as total_questions,
                        SUM(correct_answers) as total_correct
                    FROM quiz_sessions 
                    WHERE completed_at IS NOT NULL
                """)
                quiz_stats = cursor.fetchone()
                
                # File upload statistics
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total_uploads,
                        SUM(CASE WHEN processed_successfully = 1 THEN 1 ELSE 0 END) as successful_uploads
                    FROM file_uploads
                """)
                upload_stats = cursor.fetchone()
                
                return {
                    'total_users': total_users,
                    'total_quizzes': quiz_stats[0] if quiz_stats[0] else 0,
                    'average_score': round(quiz_stats[1], 1) if quiz_stats[1] else 0,
                    'total_questions': quiz_stats[2] if quiz_stats[2] else 0,
                    'total_correct_answers': quiz_stats[3] if quiz_stats[3] else 0,
                    'total_uploads': upload_stats[0] if upload_stats[0] else 0,
                    'successful_uploads': upload_stats[1] if upload_stats[1] else 0
                }
                
        except Exception as e:
            logger.error(f"Error getting global stats: {e}")
            return {}
    
    def cleanup_old_data(self, days: int = 30) -> bool:
        """Clean up data older than specified days"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cutoff_date = datetime.now() - timedelta(days=days)
                
                # Clean old usage stats
                cursor.execute("""
                    DELETE FROM usage_stats 
                    WHERE timestamp < ?
                """, (cutoff_date,))
                
                # Clean incomplete quiz sessions
                cursor.execute("""
                    DELETE FROM quiz_sessions 
                    WHERE completed_at IS NULL AND started_at < ?
                """, (cutoff_date,))
                
                conn.commit()
                logger.info(f"Cleaned up data older than {days} days")
                return True
                
        except Exception as e:
            logger.error(f"Error cleaning up old data: {e}")
            return False
