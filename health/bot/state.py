"""Shared runtime state for the medical bot."""

diet_profiles = {}  # user_id -> last diet profile/preferences
users_waiting_for_diet_info = set()
users_waiting_for_vaccine_info = set()
completed_diagnoses = {}


