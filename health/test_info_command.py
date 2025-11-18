import sys
sys.path.append('c:/Users/SriVidya/Desktop/health')

# Test if info_command is properly defined
try:
    from medical_bot import info_command
    print("✅ info_command is defined")
except ImportError as e:
    print(f"❌ Failed to import info_command: {e}")

# Test if all required handlers are defined
handlers = [
    'info_handler', 'diet_handler', 'scan_handler', 'start_handler',
    'hospital_handler', 'emergency_handler', 'encyclopedia_handler',
    'pharmacy_handler', 'updates_handler', 'vaccine_handler'
]

print("\nChecking handlers:")
for handler in handlers:
    try:
        exec(f"from medical_bot import {handler}")
        print(f"✅ {handler} is defined")
    except ImportError:
        print(f"❌ {handler} is NOT defined")
