"""
Example Celery Task Implementation for Spotify Music Tracker
"""
from celery import shared_task
from django.utils import timezone
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def sync_user_recently_played(self, user_id: int):
    """
    Worker task syncs recently played tracks for a single user.
    """
    try:
        from django.contrib.auth.models import User
        user = User.objects.get(id=user_id)
        profile = getattr(user, 'spotify_profile', None)
        
        if not profile or not profile.is_sync_active:
            logger.info(f"Skipping sync for user {user_id}: sync is disabled.")
            return {"status": "skipped", "user_id": user_id}

        # 1. Fetch recently played tracks via Ingestion Service
        # tracks_data = spotify_service.get_recently_played(profile, after=last_cursor)

        # 2. Batch insert with conflict resolution
        # created_count = batch_insert_listening_history(user, tracks_data)

        # 3. Update last_synced_at timestamp
        profile.last_synced_at = timezone.now()
        profile.save(update_fields=['last_synced_at'])

        logger.info(f"Successfully synced tracks for user {user_id}")
        return {"status": "success", "user_id": user_id}

    except Exception as exc:
        logger.error(f"Error syncing user {user_id}: {exc}")
        # Retry with exponential backoff if error is transient
        raise self.retry(exc=exc)
