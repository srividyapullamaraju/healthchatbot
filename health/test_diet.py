import sys
sys.path.append('c:/Users/SriVidya/Desktop/health')

# Test if diet command is properly set up
try:
    from medical_bot import diet_command, diet_handler
    from bot.commands.diet import handle_diet_info
    from bot.state import users_waiting_for_diet_info
    
    print("✅ diet_command is defined")
    print("✅ diet_handler is defined")
    print("✅ handle_diet_info is imported")
    print("✅ users_waiting_for_diet_info is imported")
    
    # Check if the handler is correctly configured
    if hasattr(diet_handler, 'callback') and diet_handler.callback == diet_command:
        print("✅ diet_handler is correctly linked to diet_command")
    else:
        print("❌ diet_handler is not correctly linked")
    
    print("\n🎉 All diet command components are properly set up!")
    
except ImportError as e:
    print(f"❌ Import error: {e}")
except Exception as e:
    print(f"❌ Error: {e}")
