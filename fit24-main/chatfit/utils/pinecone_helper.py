'''
import os
from pinecone import Pinecone, ServerlessSpec
from datetime import datetime
import time
import json

class PineconeHelper:
    """Enhanced Pinecone helper for chat history and progress tracking"""
    
    def __init__(self):
        self.api_key = os.getenv("PINECONE_API_KEY")
        self.index_name = os.getenv("PINECONE_INDEX_NAME", "fitness-chat-history")
        
        if not self.api_key:
            print("⚠️ Pinecone API key not configured")
            self.configured = False
            return
        
        try:
            # Initialize Pinecone
            self.pc = Pinecone(api_key=self.api_key)
            
            # Create index if needed
            self._ensure_index_exists()
            
            # Connect to index
            self.index = self.pc.Index(self.index_name)
            self.configured = True
            print(f"✅ Pinecone connected: {self.index_name}")
        
        except Exception as e:
            print(f"❌ Pinecone initialization error: {str(e)}")
            self.configured = False
    
    def _ensure_index_exists(self):
        """Create index if it doesn't exist"""
        try:
            existing_indexes = self.pc.list_indexes()
            index_names = [idx.name for idx in existing_indexes.indexes()]
        except:
            index_names = []
        
        if self.index_name not in index_names:
            print(f"Creating Pinecone index: {self.index_name}")
            try:
                self.pc.create_index(
                    name=self.index_name,
                    dimension=3072,  # embedding-001 dimension
                    metric='cosine',
                    spec=ServerlessSpec(
                        cloud='aws',
                        region='us-east-1'
                    )
                )
                time.sleep(15)  # Wait for index to be ready
                print(f"✅ Index created: {self.index_name}")
            except Exception as e:
                print(f"Index creation error: {str(e)}")
    
    def store_conversation(self, entry_id: str, embedding: list, conversation_data: dict, feedback: str):
        """
        Store a complete conversation entry with health data
        
        Args:
            entry_id: Unique conversation ID
            embedding: Vector embedding of the conversation
            conversation_data: Dict with mood, meal, steps, sleep, heart_rate
            feedback: AI-generated feedback text
        """
        if not self.configured:
            print("Pinecone not configured, skipping storage")
            return False
        
        try:
            # Prepare metadata (Pinecone has limits on metadata size)
            metadata = {
                'timestamp': datetime.now().isoformat(),
                'date': datetime.now().strftime('%Y-%m-%d'),
                'mood': str(conversation_data.get('mood', 'unknown')),
                'meal': str(conversation_data.get('meal', 'not provided'))[:500],  # Truncate long meals
                'steps': int(conversation_data.get('steps', 0) or 0),
                'sleep': float(conversation_data.get('sleep', 0) or 0),
                'heart_rate': int(conversation_data.get('heart_rate', 0) or 0),
                'feedback_preview': feedback[:500] if feedback else '',  # Preview only
                'fitbit_connected': conversation_data.get('fitbit_connected', False),
                'data_source': 'fitbit' if conversation_data.get('fitbit_connected') else 'manual'
            }
            
            # Upsert to Pinecone
            self.index.upsert(
                vectors=[{
                    "id": entry_id,
                    "values": embedding,
                    "metadata": metadata
                }]
            )
            
            print(f"✅ Stored entry: {entry_id}")
            return True
        
        except Exception as e:
            print(f"❌ Storage error: {str(e)}")
            return False
    
    def get_user_history(self, user_id: str = "default", limit: int = 30):
        """
        Get user's conversation history (for progress tracking)
        
        Args:
            user_id: User identifier (can be added later for multi-user)
            limit: Number of recent entries
        
        Returns:
            List of conversation entries sorted by date
        """
        if not self.configured:
            return []
        
        try:
            # Query recent entries
            # Note: This is a workaround - ideally filter by user_id in metadata
            results = self.index.query(
                vector=[0.0] * 3072,  # Dummy vector
                top_k=limit,
                include_metadata=True
            )
            
            # Sort by timestamp
            entries = []
            for match in results.matches:
                metadata = match.metadata
                entries.append({
                    'id': match.id,
                    'date': metadata.get('date'),
                    'timestamp': metadata.get('timestamp'),
                    'mood': metadata.get('mood'),
                    'meal': metadata.get('meal'),
                    'steps': metadata.get('steps', 0),
                    'sleep': metadata.get('sleep', 0),
                    'heart_rate': metadata.get('heart_rate', 0),
                    'score': match.score
                })
            
            # Sort by date descending
            entries.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
            return entries
        
        except Exception as e:
            print(f"History fetch error: {str(e)}")
            return []
    
    def get_progress_data(self, days: int = 30):
        """
        Get aggregated progress data for charts
        
        Args:
            days: Number of days to retrieve
        
        Returns:
            Dict with dates and metrics for visualization
        """
        if not self.configured:
            return None
        
        try:
            history = self.get_user_history(limit=days * 3)  # Get more to ensure coverage
            
            if not history:
                return None
            
            # Aggregate by date
            from collections import defaultdict
            daily_data = defaultdict(lambda: {
                'steps': [],
                'sleep': [],
                'heart_rate': [],
                'mood_counts': defaultdict(int)
            })
            
            for entry in history:
                date = entry.get('date')
                if not date:
                    continue
                
                if entry.get('steps'):
                    daily_data[date]['steps'].append(entry['steps'])
                if entry.get('sleep'):
                    daily_data[date]['sleep'].append(entry['sleep'])
                if entry.get('heart_rate'):
                    daily_data[date]['heart_rate'].append(entry['heart_rate'])
                if entry.get('mood'):
                    daily_data[date]['mood_counts'][entry['mood']] += 1
            
            # Calculate averages
            progress_data = {
                'dates': [],
                'steps': [],
                'sleep': [],
                'heart_rate': [],
                'dominant_mood': []
            }
            
            for date in sorted(daily_data.keys(), reverse=True)[:days]:
                progress_data['dates'].append(date)
                
                # Average steps
                steps_avg = sum(daily_data[date]['steps']) / len(daily_data[date]['steps']) if daily_data[date]['steps'] else 0
                progress_data['steps'].append(int(steps_avg))
                
                # Average sleep
                sleep_avg = sum(daily_data[date]['sleep']) / len(daily_data[date]['sleep']) if daily_data[date]['sleep'] else 0
                progress_data['sleep'].append(round(sleep_avg, 1))
                
                # Average heart rate
                hr_avg = sum(daily_data[date]['heart_rate']) / len(daily_data[date]['heart_rate']) if daily_data[date]['heart_rate'] else 0
                progress_data['heart_rate'].append(int(hr_avg))
                
                # Dominant mood
                mood_counts = daily_data[date]['mood_counts']
                dominant_mood = max(mood_counts, key=mood_counts.get) if mood_counts else 'unknown'
                progress_data['dominant_mood'].append(dominant_mood)
            
            # Reverse to chronological order
            for key in progress_data:
                progress_data[key] = list(reversed(progress_data[key]))
            
            return progress_data
        
        except Exception as e:
            print(f"Progress data error: {str(e)}")
            return None
    
    def find_similar_days(self, query_embedding: list, top_k: int = 5):
        """
        Find similar past conversations using vector similarity
        
        Args:
            query_embedding: Current conversation embedding
            top_k: Number of similar entries to retrieve
        
        Returns:
            List of similar past entries
        """
        if not self.configured:
            return []
        
        try:
            results = self.index.query(
                vector=query_embedding,
                top_k=top_k,
                include_metadata=True
            )
            
            similar_days = []
            for match in results.matches:
                if match.score > 0.7:  # Only high similarity
                    similar_days.append({
                        'date': match.metadata.get('date'),
                        'mood': match.metadata.get('mood'),
                        'meal': match.metadata.get('meal'),
                        'similarity': round(match.score, 2)
                    })
            
            return similar_days
        
        except Exception as e:
            print(f"Similar days error: {str(e)}")
            return []
    
    def get_stats(self):
        """Get index statistics"""
        if not self.configured:
            return None
        
        try:
            return self.index.describe_index_stats()
        except Exception as e:
            print(f"Stats error: {str(e)}")
            return None'''
"""
Pinecone Helper - User-Filtered, Deduplication-Safe Vector Store
Handles graceful degradation and deterministic IDs
"""

import os
import hashlib
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Optional
import time

try:
    from pinecone import Pinecone, ServerlessSpec
    PINECONE_AVAILABLE = True
except ImportError:
    PINECONE_AVAILABLE = False
    print("⚠️ Pinecone not installed. Run: pip install pinecone-client")

class PineconeHelper:
    """
    Enhanced Pinecone helper with:
    - Deterministic vector IDs (sha256)
    - User filtering in queries
    - Age-based filtering
    - Graceful degradation if unavailable
    """
    
    def __init__(self):
        self.api_key = os.getenv("PINECONE_API_KEY")
        self.index_name = os.getenv("PINECONE_INDEX", "ai-health-coach-768")
        self.namespace = os.getenv("PINECONE_NAMESPACE", "conversations")
        
        if not self.api_key or not PINECONE_AVAILABLE:
            print("⚠️ Pinecone not configured or library missing")
            self.configured = False
            return
        
        try:
            # Initialize Pinecone
            self.pc = Pinecone(api_key=self.api_key)
            
            # Ensure index exists
            self._ensure_index_exists()
            
            # Connect to index
            self.index = self.pc.Index(self.index_name)
            self.configured = True
            print(f"✅ Pinecone connected: {self.index_name}")
        
        except Exception as e:
            print(f"❌ Pinecone initialization error: {str(e)}")
            self.configured = False
    
    def _ensure_index_exists(self):
     """Create index if it doesn't exist"""
     try:
        # Pinecone v3 returns a plain list (names/objects), not .indexes()
        existing = self.pc.list_indexes()
        index_names = []
        for idx in existing:
            if isinstance(idx, str):
                name = idx
            elif isinstance(idx, dict):
                name = idx.get("name")
            else:
                name = getattr(idx, "name", None)
            if name:
                index_names.append(name)

        if self.index_name not in index_names:
            print(f"Creating Pinecone index: {self.index_name}")

            # Use class attr if present, else .env override, else default 768
            dimension = getattr(self, "dimension", None) or int(os.getenv("PINECONE_DIMENSION", "768"))

            self.pc.create_index(
                name=self.index_name,
                dimension=dimension,
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1")
            )

            # Wait briefly for readiness
            time.sleep(10)
            print(f"✅ Index created: {self.index_name}")

     except Exception as e:
        print(f"⚠️ Index creation check failed: {str(e)}")

     except Exception as e:
             print(f"⚠️ Index creation check failed: {str(e)}")
    
    def _generate_vector_id(self, user_id: str, timestamp: str, role: str, text: str) -> str:
        """
        Generate deterministic vector ID to prevent duplicates
        
        Args:
            user_id: User identifier
            timestamp: UTC ISO timestamp
            role: "user" or "assistant"
            text: Message content (first 100 chars used)
        
        Returns:
            SHA256 hash as vector ID
        """
        # Use first 100 chars of text to keep ID stable
        text_snippet = text[:100]
        id_string = f"{user_id}_{timestamp}_{role}_{text_snippet}"
        return hashlib.sha256(id_string.encode()).hexdigest()
    
    def store_message(
        self,
        vector_id: str,
        user_id: str,
        embedding: List[float],
        text: str,
        role: str,
        timestamp: str
    ) -> bool:
        """
        Store a conversation message with metadata
        
        Args:
            vector_id: Deterministic ID (from _generate_vector_id)
            user_id: User identifier
            embedding: 3072-dim vector
            text: Message content
            role: "user" or "assistant"
            timestamp: UTC ISO timestamp
        
        Returns:
            True if successful, False otherwise
        """
        if not self.configured:
            print("⚠️ Pinecone not configured, skipping storage")
            return False
        
        try:
            # Prepare metadata (Pinecone has size limits)
            metadata = {
                "user_id": str(user_id),
                "text": text[:1000],  # Truncate to avoid metadata size limits
                "role": role,
                "timestamp": timestamp,
                "date": timestamp.split('T')[0]  # YYYY-MM-DD for filtering
            }
            
            # Upsert to Pinecone
            self.index.upsert(
                vectors=[{
                    "id": vector_id,
                    "values": embedding,
                    "metadata": metadata
                }],
                namespace=self.namespace
            )
            
            return True
        
        except Exception as e:
            print(f"⚠️ Pinecone storage error (non-critical): {str(e)}")
            return False
    
    def search_similar(
        self,
        user_id: str,
        query_embedding: List[float],
        top_k: int = 5,
        max_age_days: Optional[int] = 30
    ) -> List[Dict]:
        """
        Search for similar messages with user filtering
        
        Args:
            user_id: Filter results to this user only
            query_embedding: Query vector
            top_k: Number of results
            max_age_days: Only return messages newer than this (None = all)
        
        Returns:
            List of matches with metadata
        """
        if not self.configured:
            print("⚠️ Pinecone not available, returning empty context")
            return []
        
        try:
            # Build filter
            filter_dict = {"user_id": {"$eq": str(user_id)}}
            
            # Add age filter if specified
            if max_age_days:
                cutoff_date = (datetime.now(timezone.utc) - timedelta(days=max_age_days)).strftime("%Y-%m-%d")
                filter_dict["date"] = {"$gte": cutoff_date}
            
            # Query Pinecone
            results = self.index.query(
                vector=query_embedding,
                top_k=top_k,
                filter=filter_dict,
                include_metadata=True,
                namespace=self.namespace
            )
            
            # Extract matches
            matches = []
            for match in results.matches:
                matches.append({
                    "id": match.id,
                    "score": match.score,
                    "metadata": match.metadata
                })
            
            return matches
        
        except Exception as e:
            print(f"⚠️ Pinecone search error (non-critical): {str(e)}")
            return []
    
    def store_conversation(
        self,
        entry_id: str,
        embedding: List[float],
        conversation_data: Dict,
        feedback: str
    ) -> bool:
        """
        Store complete conversation entry (for progress tracking)
        
        Args:
            entry_id: Unique conversation ID
            embedding: Vector embedding
            conversation_data: Dict with mood, meal, steps, sleep, heart_rate
            feedback: AI-generated feedback
        
        Returns:
            True if successful
        """
        if not self.configured:
            return False
        
        try:
            timestamp = datetime.now(timezone.utc).isoformat()
            
            metadata = {
                "timestamp": timestamp,
                "date": timestamp.split('T')[0],
                "mood": str(conversation_data.get("mood", "unknown")),
                "meal": str(conversation_data.get("meal", "not provided"))[:500],
                "steps": int(conversation_data.get("steps", 0) or 0),
                "sleep": float(conversation_data.get("sleep", 0) or 0),
                "heart_rate": int(conversation_data.get("heart_rate", 0) or 0),
                "feedback_preview": feedback[:500] if feedback else "",
                "user_id": conversation_data.get("user_id", "default"),
                "role": "summary"  # Special role for full conversation summaries
            }
            
            self.index.upsert(
                vectors=[{
                    "id": entry_id,
                    "values": embedding,
                    "metadata": metadata
                }],
                namespace=self.namespace
            )
            
            return True
        
        except Exception as e:
            print(f"⚠️ Conversation storage error: {str(e)}")
            return False
    
    def get_user_history(
        self,
        user_id: str = "default",
        limit: int = 30,
        max_age_days: Optional[int] = 60
    ) -> List[Dict]:
        """
        Get user's conversation history for progress tracking
        
        Args:
            user_id: User identifier
            limit: Max number of entries
            max_age_days: Only return recent entries
        
        Returns:
            List of conversation entries sorted by date (newest first)
        """
        if not self.configured:
            return []
        
        try:
            # Build filter
            filter_dict = {
                "user_id": {"$eq": str(user_id)},
                "role": {"$eq": "summary"}  # Only get full conversation summaries
            }
            
            if max_age_days:
                cutoff_date = (datetime.now(timezone.utc) - timedelta(days=max_age_days)).strftime("%Y-%m-%d")
                filter_dict["date"] = {"$gte": cutoff_date}
            
            # Query with dummy vector (we want metadata filtering only)
            results = self.index.query(
                vector=[0.0] * 3072,
                top_k=limit,
                filter=filter_dict,
                include_metadata=True,
                namespace=self.namespace
            )
            
            # Extract and sort
            entries = []
            for match in results.matches:
                metadata = match.metadata
                entries.append({
                    "id": match.id,
                    "date": metadata.get("date"),
                    "timestamp": metadata.get("timestamp"),
                    "mood": metadata.get("mood"),
                    "meal": metadata.get("meal"),
                    "steps": metadata.get("steps", 0),
                    "sleep": metadata.get("sleep", 0),
                    "heart_rate": metadata.get("heart_rate", 0),
                    "score": match.score
                })
            
            # Sort by timestamp (newest first)
            entries.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
            return entries
        
        except Exception as e:
            print(f"⚠️ History fetch error: {str(e)}")
            return []
    
    def get_progress_data(self, user_id: str = "default", days: int = 30) -> Optional[Dict]:
        """
        Get aggregated progress data for visualization
        
        Args:
            user_id: User identifier
            days: Number of days to retrieve
        
        Returns:
            {
                "dates": [...],
                "steps": [...],
                "sleep": [...],
                "heart_rate": [...],
                "dominant_mood": [...]
            }
        """
        history = self.get_user_history(user_id=user_id, limit=days * 3, max_age_days=days)
        
        if not history:
            return None
        
        try:
            from collections import defaultdict
            
            # Aggregate by date
            daily_data = defaultdict(lambda: {
                "steps": [],
                "sleep": [],
                "heart_rate": [],
                "mood_counts": defaultdict(int)
            })
            
            for entry in history:
                date = entry.get("date")
                if not date:
                    continue
                
                if entry.get("steps"):
                    daily_data[date]["steps"].append(entry["steps"])
                if entry.get("sleep"):
                    daily_data[date]["sleep"].append(entry["sleep"])
                if entry.get("heart_rate"):
                    daily_data[date]["heart_rate"].append(entry["heart_rate"])
                if entry.get("mood"):
                    daily_data[date]["mood_counts"][entry["mood"]] += 1
            
            # Calculate averages
            progress = {
                "dates": [],
                "steps": [],
                "sleep": [],
                "heart_rate": [],
                "dominant_mood": []
            }
            
            for date in sorted(daily_data.keys(), reverse=True)[:days]:
                progress["dates"].append(date)
                
                # Average steps
                steps_list = daily_data[date]["steps"]
                avg_steps = sum(steps_list) // len(steps_list) if steps_list else 0
                progress["steps"].append(avg_steps)
                
                # Average sleep
                sleep_list = daily_data[date]["sleep"]
                avg_sleep = round(sum(sleep_list) / len(sleep_list), 1) if sleep_list else 0
                progress["sleep"].append(avg_sleep)
                
                # Average heart rate
                hr_list = daily_data[date]["heart_rate"]
                avg_hr = sum(hr_list) // len(hr_list) if hr_list else 0
                progress["heart_rate"].append(avg_hr)
                
                # Dominant mood
                mood_counts = daily_data[date]["mood_counts"]
                dominant = max(mood_counts, key=mood_counts.get) if mood_counts else "unknown"
                progress["dominant_mood"].append(dominant)
            
            # Reverse to chronological order
            for key in progress:
                progress[key] = list(reversed(progress[key]))
            
            return progress
        
        except Exception as e:
            print(f"⚠️ Progress data aggregation error: {str(e)}")
            return None
    
    def get_stats(self) -> Optional[Dict]:
        """Get index statistics"""
        if not self.configured:
            return None
        
        try:
            stats = self.index.describe_index_stats()
            return {
                "total_vectors": stats.total_vector_count,
                "dimension": stats.dimension,
                "namespaces": stats.namespaces
            }
        except Exception as e:
            print(f"⚠️ Stats error: {str(e)}")
            return None
