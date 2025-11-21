
from typing import List, Dict, Optional, Tuple
from database import Database


class ConstraintChecker:
    
    
    def __init__(self, db: Database):
        self.db = db
    
    def check_item_availability(self, item_name: str) -> Tuple[bool, Optional[Dict], str]:
        
        item = self.db.get_menu_item_by_name(item_name)
        
        if not item:
            return False, None, f"I'm sorry, I couldn't find '{item_name}' on our menu."
        
        if not item.get("available", False):
            return False, item, f"I'm sorry, {item['name']} is currently unavailable."
        
        return True, item, f"{item['name']} is available."
    
    def check_dietary_compatibility(self, item: Dict, dietary_preferences: List[str], 
                                   allergens_to_avoid: List[str] = None) -> Tuple[bool, str]:
        
        if not dietary_preferences and not allergens_to_avoid:
            return True, ""
        
        item_allergens = item.get("allergens", [])
        item_dietary_tags = item.get("dietary_tags", [])
        
        # Check allergens
        if allergens_to_avoid:
            conflicting_allergens = set(item_allergens) & set(allergens_to_avoid)
            if conflicting_allergens:
                return False, f"This item contains {', '.join(conflicting_allergens)} which you're avoiding."
        
        # Check dietary preferences
        if dietary_preferences:
            # If guest wants vegetarian/vegan, check if item matches
            if "vegetarian" in dietary_preferences or "vegan" in dietary_preferences:
                if "vegetarian" not in item_dietary_tags and "vegan" not in item_dietary_tags:
                    # Check if it's clearly meat-based
                    meat_keywords = ["chicken", "beef", "pork", "fish", "salmon", "meat"]
                    if any(keyword in item["name"].lower() for keyword in meat_keywords):
                        return False, "This item contains meat and doesn't match your vegetarian preference."
            
            if "vegan" in dietary_preferences:
                if "vegan" not in item_dietary_tags:
                    # Check for dairy/eggs in allergens
                    if "dairy" in item_allergens or "eggs" in item_allergens:
                        return False, "This item contains animal products and doesn't match your vegan preference."
            
            if "gluten-free" in dietary_preferences:
                if "gluten-free" not in item_dietary_tags:
                    if "gluten" in item_allergens:
                        return False, "This item contains gluten and doesn't match your gluten-free preference."
        
        return True, ""
    
    def find_compatible_items(self, dietary_preferences: List[str] = None,
                             allergens_to_avoid: List[str] = None,
                             category: str = None) -> List[Dict]:
        """Find menu items that match dietary requirements."""
        filters = {"available": True}
        
        if dietary_preferences:
            # Map preferences to dietary tags
            dietary_tags = []
            if "vegetarian" in dietary_preferences or "vegan" in dietary_preferences:
                dietary_tags.append("vegetarian")
            if "vegan" in dietary_preferences:
                dietary_tags.append("vegan")
            if "gluten-free" in dietary_preferences:
                dietary_tags.append("gluten-free")
            
            if dietary_tags:
                filters["dietary_tags"] = {"$in": dietary_tags}
        
        if allergens_to_avoid:
            filters["allergens_exclude"] = allergens_to_avoid
        
        if category:
            filters["category"] = category
        
        items = self.db.get_menu_items(filters)
        
        # Additional filtering for strict requirements
        compatible_items = []
        for item in items:
            is_compatible, _ = self.check_dietary_compatibility(
                item, dietary_preferences, allergens_to_avoid
            )
            if is_compatible:
                compatible_items.append(item)
        
        return compatible_items
    
    def calculate_estimated_delivery_time(self, items: List[Dict]) -> int:
        """Calculate estimated delivery time in minutes based on preparation times."""
        if not items:
            return 0
        
        max_prep_time = max(item.get("preparation_time", 15) for item in items)
        # Add buffer time for order processing and delivery
        return max_prep_time + 10
    
    def validate_order(self, items: List[Dict], dietary_preferences: List[str] = None,
                      allergens_to_avoid: List[str] = None) -> Tuple[bool, List[str]]:
        """
        Validate a complete order.
        Returns: (is_valid, list_of_issues)
        """
        issues = []
        
        if not items:
            issues.append("No items in the order.")
            return False, issues
        
        for item in items:
            # Check availability
            is_available, item_data, message = self.check_item_availability(item.get("name", ""))
            if not is_available:
                issues.append(message)
            
            # Check dietary compatibility
            if item_data:
                is_compatible, compat_message = self.check_dietary_compatibility(
                    item_data, dietary_preferences, allergens_to_avoid
                )
                if not is_compatible:
                    issues.append(f"{item_data['name']}: {compat_message}")
        
        return len(issues) == 0, issues

