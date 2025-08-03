"""
Rate limiter for managing user upload limits
Implements hourly and daily limits for file uploads
"""
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import defaultdict, deque

logger = logging.getLogger(__name__)

class RateLimiter:
    """Manages rate limiting for user file uploads"""
    
    def __init__(self):
        # Rate limits
        self.hourly_limit = 2
        self.daily_limit = 5
        
        # Storage for user upload times
        self.user_uploads: Dict[int, List[float]] = defaultdict(list)
        
        # Cleanup interval (in seconds)
        self.cleanup_interval = 3600  # 1 hour
        self.last_cleanup = time.time()
    
    def can_upload(self, user_id: int) -> bool:
        """
        Check if a user can upload a file
        
        Args:
            user_id: Telegram user ID
            
        Returns:
            True if user can upload, False otherwise
        """
        self._cleanup_old_uploads()
        
        current_time = time.time()
        user_uploads = self.user_uploads[user_id]
        
        # Count uploads in last hour
        hour_ago = current_time - 3600
        hourly_uploads = sum(1 for upload_time in user_uploads if upload_time > hour_ago)
        
        # Count uploads in last 24 hours
        day_ago = current_time - 86400
        daily_uploads = sum(1 for upload_time in user_uploads if upload_time > day_ago)
        
        # Check limits
        if hourly_uploads >= self.hourly_limit:
            logger.info(f"User {user_id} exceeded hourly limit: {hourly_uploads}/{self.hourly_limit}")
            return False
        
        if daily_uploads >= self.daily_limit:
            logger.info(f"User {user_id} exceeded daily limit: {daily_uploads}/{self.daily_limit}")
            return False
        
        return True
    
    def record_upload(self, user_id: int) -> None:
        """
        Record a file upload for a user
        
        Args:
            user_id: Telegram user ID
        """
        current_time = time.time()
        self.user_uploads[user_id].append(current_time)
        
        logger.info(f"Recorded upload for user {user_id} at {datetime.fromtimestamp(current_time)}")
    
    def get_limits(self, user_id: int) -> Dict[str, any]:
        """
        Get current usage and limits for a user
        
        Args:
            user_id: Telegram user ID
            
        Returns:
            Dictionary with usage information
        """
        self._cleanup_old_uploads()
        
        current_time = time.time()
        user_uploads = self.user_uploads[user_id]
        
        # Count uploads in last hour
        hour_ago = current_time - 3600
        hourly_uploads = sum(1 for upload_time in user_uploads if upload_time > hour_ago)
        
        # Count uploads in last 24 hours
        day_ago = current_time - 86400
        daily_uploads = sum(1 for upload_time in user_uploads if upload_time > day_ago)
        
        # Find next available upload time
        next_upload_time = None
        
        if hourly_uploads >= self.hourly_limit:
            # Find oldest upload in last hour
            hourly_upload_times = [t for t in user_uploads if t > hour_ago]
            if hourly_upload_times:
                oldest_hourly = min(hourly_upload_times)
                next_upload_time = oldest_hourly + 3600
        
        if daily_uploads >= self.daily_limit:
            # Find oldest upload in last day
            daily_upload_times = [t for t in user_uploads if t > day_ago]
            if daily_upload_times:
                oldest_daily = min(daily_upload_times)
                next_daily = oldest_daily + 86400
                
                if next_upload_time is None or next_daily > next_upload_time:
                    next_upload_time = next_daily
        
        # Format next upload time
        next_upload_str = "الآن"
        if next_upload_time:
            time_diff = next_upload_time - current_time
            if time_diff > 3600:
                hours = int(time_diff // 3600)
                minutes = int((time_diff % 3600) // 60)
                next_upload_str = f"{hours} ساعة و {minutes} دقيقة"
            else:
                minutes = int(time_diff // 60)
                next_upload_str = f"{minutes} دقيقة"
        
        return {
            'hour_count': hourly_uploads,
            'hour_limit': self.hourly_limit,
            'day_count': daily_uploads,
            'day_limit': self.daily_limit,
            'next_upload': next_upload_str,
            'can_upload': hourly_uploads < self.hourly_limit and daily_uploads < self.daily_limit
        }
    
    def _cleanup_old_uploads(self) -> None:
        """Clean up old upload records to save memory"""
        current_time = time.time()
        
        # Only cleanup periodically
        if current_time - self.last_cleanup < self.cleanup_interval:
            return
        
        # Remove uploads older than 24 hours
        cutoff_time = current_time - 86400
        
        for user_id in list(self.user_uploads.keys()):
            user_uploads = self.user_uploads[user_id]
            
            # Keep only uploads from last 24 hours
            recent_uploads = [t for t in user_uploads if t > cutoff_time]
            
            if recent_uploads:
                self.user_uploads[user_id] = recent_uploads
            else:
                # Remove user entry if no recent uploads
                del self.user_uploads[user_id]
        
        self.last_cleanup = current_time
        logger.info(f"Cleaned up old upload records. Active users: {len(self.user_uploads)}")
    
    def get_stats(self) -> Dict[str, any]:
        """Get general statistics about rate limiting"""
        self._cleanup_old_uploads()
        
        current_time = time.time()
        hour_ago = current_time - 3600
        day_ago = current_time - 86400
        
        total_users = len(self.user_uploads)
        active_hour = 0
        active_day = 0
        total_uploads_hour = 0
        total_uploads_day = 0
        
        for user_id, uploads in self.user_uploads.items():
            hourly_uploads = sum(1 for t in uploads if t > hour_ago)
            daily_uploads = sum(1 for t in uploads if t > day_ago)
            
            if hourly_uploads > 0:
                active_hour += 1
                total_uploads_hour += hourly_uploads
            
            if daily_uploads > 0:
                active_day += 1
                total_uploads_day += daily_uploads
        
        return {
            'total_users': total_users,
            'active_users_hour': active_hour,
            'active_users_day': active_day,
            'total_uploads_hour': total_uploads_hour,
            'total_uploads_day': total_uploads_day,
            'hourly_limit': self.hourly_limit,
            'daily_limit': self.daily_limit
        }
    
    def reset_user_limits(self, user_id: int) -> None:
        """
        Reset limits for a specific user (admin function)
        
        Args:
            user_id: Telegram user ID
        """
        if user_id in self.user_uploads:
            del self.user_uploads[user_id]
            logger.info(f"Reset limits for user {user_id}")
