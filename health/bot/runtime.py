"""Holds shared runtime resources like Gemini models."""

text_model = None

def set_text_model(model):
    global text_model
    text_model = model


