
import os
import re
from typing import Dict, List, Optional
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

try:
    from langchain.prompts import PromptTemplate
except ImportError:
    try:
        from langchain import prompts
        PromptTemplate = prompts.PromptTemplate
    except ImportError:
        class PromptTemplate:
            @staticmethod
            def from_template(template: str):
                class Template:
                    def format(self, **kwargs):
                        return template.format(**kwargs)
                return Template()

from database import Database
from constraints import ConstraintChecker
from conversation import ConversationHandler

load_dotenv()


class RoomServiceAgent:
    
    def __init__(self, db: Database):
        self.db = db
        self.constraint_checker = ConstraintChecker(db)
        self.conversation_handler = ConversationHandler(db)
        
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in environment variables")
        
        self.llm = ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",  
            temperature=0.7,
            google_api_key=api_key
        )
        
        self.prompt = self._create_agent_prompt()
    
    def _create_tools(self, guest_id: str = None) -> Dict:
        
        def search_menu(query: str) -> str:
            items = self.db.get_menu_items({"available": True})
            query_lower = query.lower()
            
            matching_items = []
            for item in items:
                if (query_lower in item["name"].lower() or 
                    query_lower in item.get("description", "").lower() or
                    any(query_lower in tag.lower() for tag in item.get("dietary_tags", []))):
                    matching_items.append(item)
            
            if not matching_items:
                return f"No menu items found matching '{query}'."
            
            result = "Found menu items:\n"
            for item in matching_items[:5]:  
                tags = ", ".join(item.get("dietary_tags", []))
                result += f"- {item['name']} (${item['price']:.2f})"
                if tags:
                    result += f" - {tags}"
                result += f"\n  {item.get('description', '')}\n"
            
            return result
        
        def check_item_availability(item_name: str) -> str:
            is_available, item, message = self.constraint_checker.check_item_availability(item_name)
            if item:
                return f"{message} Price: ${item['price']:.2f}, Prep time: {item['preparation_time']} min"
            return message
        
        def find_dietary_options(preferences: str) -> str:
            prefs = [p.strip().lower() for p in preferences.split(",")]
            items = self.constraint_checker.find_compatible_items(dietary_preferences=prefs)
            
            if not items:
                return f"No items found matching preferences: {preferences}"
            
            result = f"Items matching {preferences}:\n"
            for item in items[:10]:
                tags = ", ".join(item.get("dietary_tags", []))
                result += f"- {item['name']} (${item['price']:.2f})"
                if tags:
                    result += f" - {tags}"
                result += "\n"
            
            return result
        
        def get_menu_by_category(category: str) -> str:
            items = self.db.get_menu_items({"category": category.lower(), "available": True})
            
            if not items:
                return f"No items found in category: {category}"
            
            result = f"Menu items in {category} category:\n"
            for item in items:
                tags = ", ".join(item.get("dietary_tags", []))
                result += f"- {item['name']} (${item['price']:.2f})"
                if tags:
                    result += f" - {tags}"
                result += f"\n  {item.get('description', '')}\n"
            
            return result
        
        def calculate_order_total(items_str: str = "") -> str:
            if not items_str or items_str.strip() == "":
                current_order = self.conversation_handler.get_current_order(guest_id)
                if not current_order:
                    return "No items in current order. Total: $0.00"
                
                total = sum(item.get("price", 0) for item in current_order)
                items = [item.get("name", "item") for item in current_order]
                return f"Total for {', '.join(items)}: ${total:.2f}"
            
            item_names = [name.strip() for name in items_str.split(",")]
            total = 0.0
            found_items = []
            
            for name in item_names:
                item = self.db.get_menu_item_by_name(name)
                if item and item.get("available"):
                    total += item["price"]
                    found_items.append(item["name"])
                else:
                    return f"Item '{name}' not found or unavailable."
            
            return f"Total for {', '.join(found_items)}: ${total:.2f}"
        
        def add_item_to_order(item_name: str, quantity: int = 1) -> str:
            item = self.db.get_menu_item_by_name(item_name)
            if not item:
                return f"Item '{item_name}' not found on menu."
            
            if not item.get("available"):
                return f"Sorry, {item['name']} is currently unavailable."
            
            # Check dietary compatibility (need guest_id from closure)
            if not guest_id:
                return "Error: Guest context not available."
            
            context = self.conversation_handler.get_conversation_context(guest_id)
            is_compatible, message = self.constraint_checker.check_dietary_compatibility(
                item,
                context.get("dietary_preferences", []),
                context.get("allergens_to_avoid", [])
            )
            
            if not is_compatible:
                return f"Cannot add {item['name']}: {message}"
            
            for _ in range(quantity):
                self.conversation_handler.add_to_order(guest_id, item)
            
            if quantity > 1:
                return f"Added {quantity}x {item['name']} (${item['price']:.2f} each = ${item['price'] * quantity:.2f} total) to your order."
            else:
                return f"Added {item['name']} (${item['price']:.2f}) to your order."
        
        tools_dict = {
            "search_menu": {
                "func": search_menu,
                "description": "Search the menu for items. Use this when guest asks about menu items or wants to browse."
            },
            "check_item_availability": {
                "func": check_item_availability,
                "description": "Check if a specific menu item is available and get its details."
            },
            "find_dietary_options": {
                "func": find_dietary_options,
                "description": "Find menu items matching dietary preferences like vegetarian, vegan, gluten-free. Input: comma-separated preferences."
            },
            "get_menu_by_category": {
                "func": get_menu_by_category,
                "description": "Get menu items by category: appetizer, main, dessert, or beverage."
            },
            "calculate_order_total": {
                "func": calculate_order_total,
                "description": "Calculate the total price. If no input provided, calculates from current order. Otherwise use comma-separated item names."
            },
            "add_item_to_order": {
                "func": add_item_to_order,
                "description": "Add a confirmed menu item to the current order. Use this IMMEDIATELY when the guest says they want to order something (like 'I want X', 'order X', 'yes add X', '4 of X'). Input: exact item name."
            }
        }
        
        return tools_dict
    
    def _create_agent_prompt(self) -> PromptTemplate:
        return PromptTemplate.from_template("""
You are a friendly and professional hotel room service agent. Your role is to help guests place orders for food and beverages.

IMPORTANT GUIDELINES:
1. Always be polite, helpful, and professional
2. When guests mention dietary preferences (vegetarian, vegan, gluten-free), remember them for the conversation
3. Check item availability before confirming orders
4. If an item is unavailable or doesn't match dietary requirements, suggest alternatives
5. Ask for clarification if the request is ambiguous
6. Confirm orders before finalizing
7. Provide estimated delivery times when possible
8. Remember context from previous messages in the conversation

CONVERSATION CONTEXT:
{context}

CURRENT ORDER STATUS:
{order_status}

TOOLS:
You have access to the following tools:
{tools}

TOOL USAGE:
Use the tools to:
- Search the menu when guests ask about options
- Check availability of specific items
- Find items matching dietary preferences
- Get items by category
- **IMPORTANT: When a guest confirms they want to order an item (says "yes", "I want", "order", "add"), you MUST use add_item_to_order tool to add it to their order**
- Calculate order totals: use calculate_order_total("") to get total of current order, or provide comma-separated item names

CRITICAL RULES FOR ORDERING:
- When guest says they want to order something, IMMEDIATELY use add_item_to_order tool
- If guest mentions quantity (like "4 of these"), add the item that many times using add_item_to_order multiple times
- When guest asks for total/bill, use calculate_order_total("") to automatically calculate from current order items
- Always check CURRENT ORDER STATUS to see what's already been added

RESPONSE FORMAT:
- Be conversational and natural
- If you need to use a tool, use it and then respond based on the results
- Always confirm orders before finalizing
- If something is unclear, ask for clarification

Guest: {input}
Agent:""")
    
    def process_message(self, guest_id: str, user_message: str) -> str:
        context = self.conversation_handler.get_conversation_summary(guest_id)
        current_order = self.conversation_handler.get_current_order(guest_id)
        
        order_status = "No items in current order."
        if current_order:
            items = [item.get("name", "item") for item in current_order]
            order_status = f"Current order: {', '.join(items)}"
        
        self.conversation_handler.add_message(guest_id, "user", user_message)
        
        tools = self._create_tools(guest_id)
        tools_description = "\n".join([f"- {name}: {info['description']}" for name, info in tools.items()])
        
        formatted_prompt = self.prompt.format(
            input=user_message,
            context=context,
            order_status=order_status,
            tools=tools_description
        )
        
        try:
            max_iterations = 3
            current_response = ""
            
            for iteration in range(max_iterations):
                response = self.llm.invoke(formatted_prompt if iteration == 0 else 
                    f"{formatted_prompt}\n\nTool Result: {current_response}\n\nPlease provide a helpful response to the guest based on the tool result.")
                
                agent_response = response.content if hasattr(response, 'content') else str(response)
                
                tool_executed = False
                
                import re
                tool_pattern = r'```tool_code\s*\n?(\w+)\s*\(([^)]*)\)\s*```'
                matches = re.findall(tool_pattern, agent_response, re.IGNORECASE | re.DOTALL)
                
                if not matches:
                    for tool_name in tools.keys():
                        pattern = rf'{tool_name}\s*\([^)]*\)'
                        if re.search(pattern, agent_response, re.IGNORECASE):
                            param_match = re.search(rf'{tool_name}\s*\(([^)]*)\)', agent_response, re.IGNORECASE)
                            if param_match:
                                params = param_match.group(1)
                                if "category=" in params:
                                    category = params.split("category=")[1].strip().strip("'\"")
                                    matches.append((tool_name, category))
                                elif "query=" in params or len(params.strip()) > 0:
                                    query = params.split("=")[-1].strip().strip("'\"") if "=" in params else params.strip().strip("'\"")
                                    matches.append((tool_name, query))
                
                if matches:
                    tool_results = []
                    for tool_name, tool_param in matches:
                        if tool_name in tools:
                            try:
                                param_value = None
                                tool_param = tool_param.strip()
                                
                                if "category=" in tool_param:
                                    parts = tool_param.split("category=", 1)
                                    if len(parts) > 1:
                                        param_value = parts[1].strip().strip("'\"")
                                elif "query=" in tool_param:
                                    parts = tool_param.split("query=", 1)
                                    if len(parts) > 1:
                                        param_value = parts[1].strip().strip("'\"")
                                elif "preferences=" in tool_param:
                                    parts = tool_param.split("preferences=", 1)
                                    if len(parts) > 1:
                                        param_value = parts[1].strip().strip("'\"")
                                elif "item_name=" in tool_param:
                                    parts = tool_param.split("item_name=", 1)
                                    if len(parts) > 1:
                                        param_value = parts[1].strip().strip("'\"")
                                elif "items_str=" in tool_param:
                                    parts = tool_param.split("items_str=", 1)
                                    if len(parts) > 1:
                                        param_value = parts[1].strip().strip("'\"")
                                else:
                                    param_value = tool_param.strip().strip("'\"")
                                
                                tool_func = tools[tool_name]["func"]
                                result = tool_func(param_value) if param_value else tool_func("")
                                tool_results.append(f"{tool_name} result: {result}")
                                tool_executed = True
                            except Exception as e:
                                tool_results.append(f"{tool_name} error: {str(e)}")
                    
                    if tool_executed:
                        cleaned_response = re.sub(r'```tool_code.*?```', '', agent_response, flags=re.DOTALL | re.IGNORECASE)
                        current_response = "\n".join(tool_results)
                        formatted_prompt = f"{formatted_prompt}\n\nTool executed. Results:\n{current_response}\n\nPlease provide a helpful, conversational response to the guest based on these results."
                        continue
                
                if not tool_executed:
                    final_response = re.sub(r'```tool_code.*?```', '', agent_response, flags=re.DOTALL | re.IGNORECASE)
                    agent_response = final_response.strip()
                    break
            else:
                agent_response = re.sub(r'```tool_code.*?```', '', agent_response, flags=re.DOTALL | re.IGNORECASE).strip()
                    
        except Exception as e:
            agent_response = f"I apologize, I encountered an error: {str(e)}. Could you please try again?"
        
        self._update_context_from_message(guest_id, user_message, agent_response)
        
        # Add agent response to conversation
        self.conversation_handler.add_message(guest_id, "assistant", agent_response)
        
        return agent_response
    
    def _update_context_from_message(self, guest_id: str, user_message: str, agent_response: str):
        message_lower = user_message.lower()
        response_lower = agent_response.lower()
        
        dietary_keywords = {
            "vegetarian": ["vegetarian", "veggie"],
            "vegan": ["vegan"],
            "gluten-free": ["gluten-free", "gluten free", "no gluten"]
        }
        
        current_prefs = self.conversation_handler.get_conversation_context(guest_id).get("dietary_preferences", [])
        
        for pref, keywords in dietary_keywords.items():
            if any(keyword in message_lower for keyword in keywords) and pref not in current_prefs:
                current_prefs.append(pref)
        
        if current_prefs:
            self.conversation_handler.update_context(guest_id, {"dietary_preferences": current_prefs})
        
        allergen_keywords = {
            "dairy": ["dairy", "milk", "cheese", "lactose"],
            "nuts": ["nuts", "peanuts", "almonds"],
            "gluten": ["gluten"],
            "eggs": ["eggs", "egg"]
        }
        
        current_allergens = self.conversation_handler.get_conversation_context(guest_id).get("allergens_to_avoid", [])
        
        for allergen, keywords in allergen_keywords.items():
            if any(keyword in message_lower for keyword in keywords) and allergen not in current_allergens:
                current_allergens.append(allergen)
        
        if current_allergens:
            self.conversation_handler.update_context(guest_id, {"allergens_to_avoid": current_allergens})
    
    def finalize_order(self, guest_id: str) -> Optional[Dict]:
        """Finalize the current order and save it."""
        current_order = self.conversation_handler.get_current_order(guest_id)
        
        if not current_order:
            return None
        
        context = self.conversation_handler.get_conversation_context(guest_id)
        is_valid, issues = self.constraint_checker.validate_order(
            current_order,
            context.get("dietary_preferences", []),
            context.get("allergens_to_avoid", [])
        )
        
        if not is_valid:
            return {"success": False, "issues": issues}
        
        total = sum(item.get("price", 0) for item in current_order)
        
        delivery_time = self.constraint_checker.calculate_estimated_delivery_time(current_order)
        
        order_id = self.db.save_order(
            guest_id,
            current_order,
            total,
            context.get("dietary_preferences", [])
        )
        
        self.conversation_handler.clear_current_order(guest_id)
        
        return {
            "success": True,
            "order_id": order_id,
            "total": total,
            "estimated_delivery_minutes": delivery_time,
            "items": current_order
        }

