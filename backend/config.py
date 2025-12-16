import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'traffic_ai_secret_key_2024'
    DEBUG = True
    
    # Configuration Firebase
    FIREBASE_DATABASE_URL = os.environ.get('FIREBASE_DATABASE_URL', 'https://traffic-light-ai-system-default-rtdb.firebaseio.com/')