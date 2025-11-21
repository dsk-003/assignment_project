
from typing import List, Dict, Optional
from datetime import datetime
from database import Database


class ConversationHandler:
    
    def __init__(self, db: Database):
        self.db = db
        self.active_conversations = {}  # In-memory cache for active sessions
    
    def get_or_create_conversation(self, guest_id: str) -> Dict:
        
        if guest_id in self.active_conversations:
            return self.active_conversations[guest_id]
        
        # Try to load from database
        history = self.db.get_conversation_history(guest_id)
        
        conversation = {
            "guest_id": guest_id,
            "messages": history["messages"] if history else [],
            "context": {
                "dietary_preferences": [],
                "allergens_to_avoid": [],
                "current_order": [],
                "pending_clarifications": []
            }
        }
        
        # Extract context from history if available
        if history:
            for msg in history["messages"]:
                if msg.get("role") == "assistant" and "dietary_preferences" in msg.get("metadata", {}):
                    conversation["context"]["dietary_preferences"] = msg["metadata"]["dietary_preferences"]
                if msg.get("role") == "assistant" and "allergens_to_avoid" in msg.get("metadata", {}):
                    conversation["context"]["allergens_to_avoid"] = msg["metadata"]["allergens_to_avoid"]
        
        self.active_conversations[guest_id] = conversation
        return conversation
    
    def add_message(self, guest_id: str, role: str, content: str, metadata: Dict = None):
        
        conversation = self.get_or_create_conversation(guest_id)
        
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        conversation["messages"].append(message)
        
        # Persist to database periodically (every 5 messages)
        if len(conversation["messages"]) % 5 == 0:
            self.save_conversation(guest_id)
    
    def get_conversation_context(self, guest_id: str) -> Dict:
        conversation = self.get_or_create_conversation(guest_id)
        return conversation["context"]
    
    def update_context(self, guest_id: str, updates: Dict):
        conversation = self.get_or_create_conversation(guest_id)
        conversation["context"].update(updates)
    
    def get_recent_messages(self, guest_id: str, limit: int = 10) -> List[Dict]:
        conversation = self.get_or_create_conversation(guest_id)
        return conversation["messages"][-limit:]
    
    def get_conversation_summary(self, guest_id: str) -> str:
        conversation = self.get_or_create_conversation(guest_id)
        context = conversation["context"]
        
        summary_parts = []
        
        if context["dietary_preferences"]:
            summary_parts.append(f"Dietary preferences: {', '.join(context['dietary_preferences'])}")
        
        if context["allergens_to_avoid"]:
            summary_parts.append(f"Allergens to avoid: {', '.join(context['allergens_to_avoid'])}")
        
        if context["current_order"]:
            items = [item.get("name", "item") for item in context["current_order"]]
            summary_parts.append(f"Current order items: {', '.join(items)}")
        
        recent_messages = self.get_recent_messages(guest_id, 5)
        if recent_messages:
            summary_parts.append("Recent conversation:")
            for msg in recent_messages[-3:]:  # Last 3 messages
                role = "Guest" if msg["role"] == "user" else "Agent"
                summary_parts.append(f"{role}: {msg['content'][:100]}")
        
        return "\n".join(summary_parts) if summary_parts else "No previous context."
    
    def save_conversation(self, guest_id: str):
        if guest_id in self.active_conversations:
            conversation = self.active_conversations[guest_id]
            self.db.save_conversation(guest_id, conversation["messages"])
    
    def clear_current_order(self, guest_id: str):
        self.update_context(guest_id, {"current_order": []})
    
    def add_to_order(self, guest_id: str, item: Dict):
        conversation = self.get_or_create_conversation(guest_id)
        conversation["context"]["current_order"].append(item)
    
    def get_current_order(self, guest_id: str) -> List[Dict]:
        conversation = self.get_or_create_conversation(guest_id)
        return conversation["context"]["current_order"]

