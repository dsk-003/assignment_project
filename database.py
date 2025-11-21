
from pymongo import MongoClient
from datetime import datetime
from typing import List, Dict, Optional
import os
from dotenv import load_dotenv

load_dotenv()


class Database:
    """Database connection and operations manager."""
    
    def __init__(self):
        self.client = MongoClient(os.getenv("MONGODB_URI", "mongodb://localhost:27017/"))
        self.db = self.client[os.getenv("DATABASE_NAME")]
        self.menu_collection = self.db["menu_items"]
        self.orders_collection = self.db["orders"]
        self.conversations_collection = self.db["conversations"]
    
    def initialize_menu(self):
        """Initialize menu items with sample data."""
        menu_items = [
            {
                "item_id": "MENU001",
                "name": "Caesar Salad",
                "category": "appetizer",
                "price": 12.99,
                "available": True,
                "dietary_tags": ["vegetarian"],
                "allergens": ["dairy", "eggs"],
                "preparation_time": 10,
                "description": "Fresh romaine lettuce with caesar dressing"
            },
            {
                "item_id": "MENU002",
                "name": "Grilled Chicken Sandwich",
                "category": "main",
                "price": 18.99,
                "available": True,
                "dietary_tags": ["gluten-free"],
                "allergens": [],
                "preparation_time": 20,
                "description": "Grilled chicken breast with lettuce and tomato"
            },
            {
                "item_id": "MENU003",
                "name": "Vegetarian Pasta",
                "category": "main",
                "price": 16.99,
                "available": True,
                "dietary_tags": ["vegetarian"],
                "allergens": ["gluten", "dairy"],
                "preparation_time": 15,
                "description": "Penne pasta with marinara sauce and vegetables"
            },
            {
                "item_id": "MENU004",
                "name": "Beef Burger",
                "category": "main",
                "price": 19.99,
                "available": True,
                "dietary_tags": [],
                "allergens": ["gluten", "dairy", "eggs"],
                "preparation_time": 25,
                "description": "Classic beef burger with fries"
            },
            {
                "item_id": "MENU005",
                "name": "Gluten-Free Pizza",
                "category": "main",
                "price": 22.99,
                "available": True,
                "dietary_tags": ["gluten-free", "vegetarian"],
                "allergens": ["dairy"],
                "preparation_time": 30,
                "description": "Margherita pizza with gluten-free crust"
            },
            {
                "item_id": "MENU006",
                "name": "Chocolate Cake",
                "category": "dessert",
                "price": 8.99,
                "available": True,
                "dietary_tags": ["vegetarian"],
                "allergens": ["gluten", "dairy", "eggs"],
                "preparation_time": 5,
                "description": "Rich chocolate layer cake"
            },
            {
                "item_id": "MENU007",
                "name": "House Wine",
                "category": "beverage",
                "price": 15.99,
                "available": True,
                "dietary_tags": ["vegetarian", "vegan"],
                "allergens": [],
                "preparation_time": 2,
                "description": "Red or white wine selection"
            },
            {
                "item_id": "MENU008",
                "name": "Fresh Orange Juice",
                "category": "beverage",
                "price": 5.99,
                "available": True,
                "dietary_tags": ["vegetarian", "vegan", "gluten-free"],
                "allergens": [],
                "preparation_time": 3,
                "description": "Freshly squeezed orange juice"
            },
            {
                "item_id": "MENU009",
                "name": "Vegan Buddha Bowl",
                "category": "main",
                "price": 17.99,
                "available": True,
                "dietary_tags": ["vegetarian", "vegan", "gluten-free"],
                "allergens": [],
                "preparation_time": 18,
                "description": "Quinoa, roasted vegetables, and tahini dressing"
            },
            {
                "item_id": "MENU010",
                "name": "Salmon Fillet",
                "category": "main",
                "price": 24.99,
                "available": False,  # Currently unavailable
                "dietary_tags": ["gluten-free"],
                "allergens": ["fish"],
                "preparation_time": 25,
                "description": "Grilled salmon with vegetables"
            }
        ]
        
        # Clear existing menu and insert new items
        self.menu_collection.delete_many({})
        self.menu_collection.insert_many(menu_items)
        print(f"Initialized {len(menu_items)} menu items")
    
    def get_menu_items(self, filters: Optional[Dict] = None) -> List[Dict]:
        """Retrieve menu items with optional filters."""
        query = {}
        if filters:
            if "available" in filters:
                query["available"] = filters["available"]
            if "dietary_tags" in filters:
                query["dietary_tags"] = {"$in": filters["dietary_tags"]}
            if "category" in filters:
                query["category"] = filters["category"]
            if "allergens_exclude" in filters:
                query["allergens"] = {"$nin": filters["allergens_exclude"]}
        
        return list(self.menu_collection.find(query))
    
    def get_menu_item_by_name(self, name: str) -> Optional[Dict]:
        """Find menu item by name (case-insensitive partial match)."""
        return self.menu_collection.find_one({
            "name": {"$regex": name, "$options": "i"}
        })
    
    def update_item_availability(self, item_id: str, available: bool):
        """Update item availability status."""
        self.menu_collection.update_one(
            {"item_id": item_id},
            {"$set": {"available": available}}
        )
    
    def save_order(self, guest_id: str, items: List[Dict], total: float, 
                   dietary_preferences: List[str] = None) -> str:
        """Save order to database."""
        order = {
            "order_id": f"ORD{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "guest_id": guest_id,
            "items": items,
            "total": total,
            "dietary_preferences": dietary_preferences or [],
            "status": "pending",
            "created_at": datetime.now(),
            "estimated_delivery": None
        }
        result = self.orders_collection.insert_one(order)
        return order["order_id"]
    
    def save_conversation(self, guest_id: str, messages: List[Dict]):
        """Save conversation history."""
        conversation = {
            "guest_id": guest_id,
            "messages": messages,
            "updated_at": datetime.now()
        }
        self.conversations_collection.update_one(
            {"guest_id": guest_id},
            {"$set": conversation},
            upsert=True
        )
    
    def get_conversation_history(self, guest_id: str) -> Optional[Dict]:
        """Retrieve conversation history for a guest."""
        return self.conversations_collection.find_one({"guest_id": guest_id})
    
    def get_guest_orders(self, guest_id: str) -> List[Dict]:
        """Get all orders for a guest."""
        return list(self.orders_collection.find({"guest_id": guest_id}).sort("created_at", -1))

