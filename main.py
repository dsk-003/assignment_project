
import os
from database import Database
from agent import RoomServiceAgent
from dotenv import load_dotenv

load_dotenv()


def main():
    
    # Check for API key
    if not os.getenv("GEMINI_API_KEY"):
        print("ERROR: GEMINI_API_KEY not found in environment variables.")
        print("Please create a .env file with your Gemini API key.")
        return
    
   
    db = Database()
    
    menu_count = db.menu_collection.count_documents({})
    if menu_count == 0:
        print("Menu not found. Initializing menu...")
        db.initialize_menu()
    else:
        print(f"Found {menu_count} menu items in database.")
    
    print("Initializing agent...")
    agent = RoomServiceAgent(db)
    print("Agent ready!")
    print()
    
    guest_id = input("Enter guest ID (or press Enter for 'GUEST001'): ").strip()
    if not guest_id:
        guest_id = "GUEST001"
    
    print(f"\nWelcome! I'm your room service assistant. How can I help you today?")
    print("(Type 'exit' to end the conversation, 'finalize' to complete your order)")
    print()
    
    # Conversation loop
    while True:
        user_input = input("You: ").strip()
        
        if not user_input:
            continue
        
        if user_input.lower() in ["exit", "quit", "bye"]:
            agent.conversation_handler.save_conversation(guest_id)
            print("\nThank you for using our room service! Have a great day!")
            break
        
        if user_input.lower() == "finalize":
            order_result = agent.finalize_order(guest_id)
            if order_result and order_result.get("success"):
                print(f"\n✓ Order confirmed!")
                print(f"  Order ID: {order_result['order_id']}")
                print(f"  Total: ${order_result['total']:.2f}")
                print(f"  Estimated delivery: {order_result['estimated_delivery_minutes']} minutes")
                print(f"  Items: {', '.join([item.get('name', 'item') for item in order_result['items']])}")
            elif order_result:
                print(f"\n✗ Could not finalize order:")
                for issue in order_result.get("issues", []):
                    print(f"  - {issue}")
            else:
                print("\nNo items in current order to finalize.")
            print()
            continue
        
        # Process message
        try:
            response = agent.process_message(guest_id, user_input)
            print(f"\nAgent: {response}\n")
        except Exception as e:
            print(f"\nError: {str(e)}\n")
            print("Please try again or type 'exit' to end the conversation.\n")


if __name__ == "__main__":
    main()

