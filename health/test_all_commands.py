import sys
sys.path.append('c:/Users/SriVidya/Desktop/health')

# List of all expected commands and their functions
commands = {
    'start': 'start',
    'info': 'info_command',
    'tips': 'tips_command',
    'medicines': 'medicines_command',
    'taken': 'mark_taken_command',
    'missed': 'mark_missed_command',
    'adherence': 'adherence_command',
    'hospital': 'hospital_command',
    'emergency': 'emergency_command',
    'encyclopedia': 'encyclopedia_command',
    'pharmacy': 'pharmacy_command',
    'updates': 'updates_command',
    'diet': 'diet_command',
    'food': 'food_command',
    'scan': 'scan_command',
    'vaccine': 'vaccine_command',
    'report': 'report_command',
    'medicine_scanner': 'medicine_scanner_command',
    'prescription': 'prescription_command',
}

print("Checking all command functions:")
all_good = True

for cmd, func_name in commands.items():
    try:
        exec(f"from medical_bot import {func_name}")
        print(f"✅ /{cmd:<15} -> {func_name}")
    except ImportError as e:
        print(f"❌ /{cmd:<15} -> {func_name} NOT FOUND: {e}")
        all_good = False

print("\n" + "="*50)
if all_good:
    print("✅ All command functions are properly defined!")
else:
    print("❌ Some command functions are missing!")
