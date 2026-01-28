"""
Supabase service for persisting transcripts to database.
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
import uuid

from app.config import settings
from app.logging import get_logger

logger = get_logger()


class SupabaseService:
    """Service for saving and retrieving transcripts from Supabase."""
    
    def __init__(self):
        self.client = None
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize Supabase client if credentials are available."""
        if settings.SUPABASE_URL and settings.SUPABASE_KEY:
            try:
                from supabase import create_client
                self.client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
                logger.info("Supabase client initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize Supabase client: {e}")
                self.client = None
        else:
            logger.debug("Supabase credentials not configured. Database persistence disabled.")
    
    @property
    def is_available(self) -> bool:
        """Check if Supabase is configured and available."""
        return self.client is not None
    
    def save_transcript(self, transcript_data: Dict[str, Any]) -> Optional[Dict]:
        """
        Save or update a transcript in Supabase.
        
        Args:
            transcript_data: Dictionary containing transcript fields
            
        Returns:
            The saved record or None if save failed
        """
        if not self.is_available:
            logger.warning("Supabase not available. Skipping database save.")
            return None
        
        try:
            # Add timestamps
            now = datetime.utcnow().isoformat()
            transcript_data['updated_at'] = now
            if 'id' not in transcript_data:
                transcript_data['id'] = str(uuid.uuid4())
                transcript_data['created_at'] = now
            
            # Upsert the record
            result = self.client.table('transcripts').upsert(
                transcript_data,
                on_conflict='id'
            ).execute()
            
            logger.info(f"Transcript saved to Supabase: {transcript_data.get('title', 'Unknown')}")
            return result.data[0] if result.data else None
            
        except Exception as e:
            logger.error(f"Failed to save transcript to Supabase: {e}")
            return None
    
    def save_from_transcript_object(self, transcript) -> Optional[Dict]:
        """
        Save a Transcript object to Supabase.
        
        Args:
            transcript: A Transcript object from app.transcript
            
        Returns:
            The saved record or None if save failed
        """
        if not self.is_available:
            return None
        
        data = {
            'title': transcript.title,
            'loc': transcript.source.loc,
            'status': transcript.status,
            'raw_text': transcript.outputs.get('raw'),
            'corrected_text': transcript.outputs.get('corrected_text'),
            'summary': transcript.summary,
            'speakers': transcript.source.speakers,
            'tags': transcript.source.tags,
            'categories': transcript.source.category,
            'media_url': transcript.source.media,
        }
        
        # Add date if available
        if transcript.source.date:
            data['event_date'] = transcript.source.date.isoformat()
        
        return self.save_transcript(data)
    
    def get_transcript_by_id(self, transcript_id: str) -> Optional[Dict]:
        """Fetch a single transcript by ID."""
        if not self.is_available:
            return None
        
        try:
            result = self.client.table('transcripts').select('*').eq('id', transcript_id).single().execute()
            return result.data
        except Exception as e:
            logger.error(f"Failed to fetch transcript {transcript_id}: {e}")
            return None
    
    def get_all_transcripts(self, limit: int = 50, offset: int = 0) -> List[Dict]:
        """
        Fetch all transcripts with pagination.
        
        Args:
            limit: Maximum number of records to return
            offset: Number of records to skip
            
        Returns:
            List of transcript records
        """
        if not self.is_available:
            return []
        
        try:
            result = self.client.table('transcripts').select('*').order(
                'created_at', desc=True
            ).range(offset, offset + limit - 1).execute()
            return result.data or []
        except Exception as e:
            logger.error(f"Failed to fetch transcripts: {e}")
            return []
    
    def get_corrected_transcripts(self, limit: int = 50, offset: int = 0) -> List[Dict]:
        """Fetch transcripts that have corrected text."""
        if not self.is_available:
            return []
        
        try:
            result = self.client.table('transcripts').select(
                'id, title, loc, status, corrected_text, created_at'
            ).not_.is_('corrected_text', 'null').order(
                'created_at', desc=True
            ).range(offset, offset + limit - 1).execute()
            return result.data or []
        except Exception as e:
            logger.error(f"Failed to fetch corrected transcripts: {e}")
            return []
    
    def get_summaries(self, limit: int = 50, offset: int = 0) -> List[Dict]:
        """Fetch transcripts that have summaries."""
        if not self.is_available:
            return []
        
        try:
            result = self.client.table('transcripts').select(
                'id, title, loc, status, summary, created_at'
            ).not_.is_('summary', 'null').order(
                'created_at', desc=True
            ).range(offset, offset + limit - 1).execute()
            return result.data or []
        except Exception as e:
            logger.error(f"Failed to fetch summaries: {e}")
            return []


# Singleton instance
_supabase_service: Optional[SupabaseService] = None


def get_supabase_service() -> SupabaseService:
    """Get the singleton SupabaseService instance."""
    global _supabase_service
    if _supabase_service is None:
        _supabase_service = SupabaseService()
    return _supabase_service
