from flask import Flask, request
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from simulation import TrafficSimulation
from firebase_service import FirebaseService
import time
import threading
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'traffic_ai_secret_key_2024')
app.config['DEBUG'] = True

# Initialiser Firebase avec gestion d'erreur robuste
firebase_service = None
try:
    firebase_service = FirebaseService(
        credential_path='firebase_admin.json' if os.path.exists('firebase_admin.json') else None,
        database_url=os.getenv('FIREBASE_DATABASE_URL', 'https://traffic-light-ai-system-default-rtdb.firebaseio.com/')
    )
    print("✅ Firebase initialisé avec succès")
except Exception as e:
    print(f"⚠️  Firebase non disponible: {e}")
    print("🔧 Mode développement sans persistance activé")
    firebase_service = None

# Configuration Socket.IO
socketio = SocketIO(
    app, 
    cors_allowed_origins="*", 
    async_mode='threading',
    ping_timeout=60,
    ping_interval=25,
    logger=True,
    engineio_logger=False
)
CORS(app)

# Instance de simulation
simulation = TrafficSimulation(firebase_service=firebase_service)

def simulation_thread():
    """Thread pour mettre à jour la simulation en continu"""
    print("🎮 Thread simulation démarré")
    while True:
        try:
            simulation.update()
            socketio.emit('simulation_update', simulation.get_simulation_data())
        except Exception as e:
            print(f"❌ Erreur thread simulation: {e}")
        time.sleep(0.1)  # 10 FPS

# Démarrer le thread de simulation
try:
    thread = threading.Thread(target=simulation_thread, daemon=True)
    thread.start()
    print("✅ Thread simulation activé")
except Exception as e:
    print(f"❌ Erreur démarrage thread: {e}")

# Routes HTTP
@app.route('/')
def index():
    return {
        "message": "Traffic AI Simulation API is running!", 
        "status": "success",
        "firebase_connected": firebase_service is not None and firebase_service.is_connected,
        "simulation_running": simulation.is_running
    }

@app.route('/api/health')
def health_check():
    return {
        "status": "healthy", 
        "firebase_connected": firebase_service is not None and firebase_service.is_connected,
        "simulation_running": simulation.is_running,
        "timestamp": time.time()
    }

@app.route('/api/history')
def get_history():
    """Récupérer l'historique des simulations"""
    try:
        if firebase_service and firebase_service.is_connected:
            history = firebase_service.get_simulation_history(limit=10)
            return {"status": "success", "history": history}
        return {"status": "success", "history": {}, "message": "Firebase non disponible"}
    except Exception as e:
        return {"status": "error", "message": f"Erreur historique: {str(e)}", "history": {}}

@app.route('/api/stats')
def get_stats():
    """Récupérer les statistiques globales"""
    try:
        if firebase_service and firebase_service.is_connected:
            stats = firebase_service.get_performance_stats()
            return {"status": "success", "stats": stats}
        return {"status": "success", "stats": {}, "message": "Firebase non disponible"}
    except Exception as e:
        return {"status": "error", "message": f"Erreur stats: {str(e)}", "stats": {}}

@app.route('/api/start-simulation', methods=['POST'])
def api_start_simulation():
    """API pour démarrer une simulation avec Firebase"""
    try:
        config = request.get_json() or {}
        
        # Démarrer la simulation
        simulation.start_simulation()
        
        # Créer l'entrée Firebase si disponible
        simulation_id = None
        if firebase_service and firebase_service.is_connected:
            try:
                simulation_id = firebase_service.start_simulation(config)
                print(f"🔥 Simulation Firebase créée: {simulation_id}")
            except Exception as e:
                print(f"⚠️  Erreur Firebase: {e}")
                simulation_id = f"fallback_{int(time.time())}"
        else:
            simulation_id = f"local_{int(time.time())}"
        
        return {
            "status": "success", 
            "simulation_id": simulation_id,
            "message": "Simulation démarrée"
        }
        
    except Exception as e:
        return {"status": "error", "message": f"Erreur: {str(e)}"}, 500

@app.route('/api/stop-simulation', methods=['POST'])
def api_stop_simulation():
    """API pour arrêter une simulation avec Firebase"""
    try:
        data = request.get_json() or {}
        simulation_id = data.get('simulation_id')
        final_metrics = data.get('final_metrics')
        
        # Arrêter la simulation
        simulation.stop_simulation()
        
        # Mettre à jour Firebase si disponible
        success = True
        if (firebase_service and firebase_service.is_connected and 
            simulation_id and not simulation_id.startswith(('local_', 'fallback_'))):
            try:
                success = firebase_service.stop_simulation(simulation_id, final_metrics)
                print(f"🔥 Simulation Firebase arrêtée: {simulation_id}")
            except Exception as e:
                print(f"⚠️  Erreur arrêt Firebase: {e}")
                success = False
        
        return {
            "status": "success" if success else "warning",
            "message": "Simulation arrêtée" + (" (sans Firebase)" if not success else "")
        }
        
    except Exception as e:
        return {"status": "error", "message": f"Erreur: {str(e)}"}, 500

@app.route('/api/emergency-event', methods=['POST'])
def api_emergency_event():
    """API pour créer un événement d'urgence"""
    try:
        data = request.get_json() or {}
        simulation_id = data.get('simulation_id')
        road = data.get('road')
        
        if not road:
            return {"status": "error", "message": "Route manquante"}, 400
        
        # Créer l'événement d'urgence dans la simulation
        simulation.add_emergency_vehicle(road)
        
        # Créer l'événement Firebase si disponible
        event_id = None
        if (firebase_service and firebase_service.is_connected and 
            simulation_id and not simulation_id.startswith(('local_', 'fallback_'))):
            try:
                event_id = firebase_service.create_emergency_event(simulation_id, road)
            except Exception as e:
                print(f"⚠️  Erreur événement Firebase: {e}")
                event_id = f"local_emergency_{int(time.time())}"
        else:
            event_id = f"local_emergency_{int(time.time())}"
        
        return {
            "status": "success", 
            "event_id": event_id,
            "message": f"Véhicule urgence route {road}"
        }
        
    except Exception as e:
        return {"status": "error", "message": f"Erreur: {str(e)}"}, 500

# Routes Socket.IO
@socketio.on('connect')
def handle_connect():
    print(f'✅ Client connecté - Sid: {request.sid}')
    try:
        emit('simulation_update', simulation.get_simulation_data())
        
        # Historique Firebase (optionnel)
        if firebase_service and firebase_service.is_connected:
            try:
                history = firebase_service.get_simulation_history(limit=5)
                emit('history_update', history)
                print("✅ Historique envoyé")
            except Exception as e:
                print(f"⚠️  Historique non disponible: {e}")
                emit('history_update', {})
    except Exception as e:
        print(f"❌ Erreur connexion: {e}")

@socketio.on('disconnect')
def handle_disconnect():
    print(f'❌ Client déconnecté - Sid: {request.sid}')

@socketio.on('start_simulation')
def handle_start_simulation():
    """Démarrer la simulation"""
    print('🎯 Événement start_simulation reçu')
    try:
        simulation.start_simulation()
        emit('simulation_update', simulation.get_simulation_data())
        print('🚦 Simulation démarrée')
    except Exception as e:
        print(f'❌ Erreur démarrage: {e}')
        emit('notification', {'type': 'error', 'message': f'Erreur: {str(e)}'})

@socketio.on('stop_simulation')
def handle_stop_simulation():
    """Arrêter la simulation"""
    print('🎯 Événement stop_simulation reçu')
    try:
        simulation.stop_simulation()
        emit('simulation_update', simulation.get_simulation_data())
        print('🛑 Simulation arrêtée')
    except Exception as e:
        print(f'❌ Erreur arrêt: {e}')
        emit('notification', {'type': 'error', 'message': f'Erreur: {str(e)}'})

@socketio.on('set_simulation_speed')
def handle_set_speed(data):
    """Changer la vitesse de simulation"""
    try:
        speed = data.get('speed', 1)
        simulation.set_simulation_speed(speed)
        print(f'⚡ Vitesse changée: {speed}x')
    except Exception as e:
        print(f'❌ Erreur vitesse: {e}')

@socketio.on('add_emergency_vehicle')
def handle_emergency_vehicle(data):
    """Ajouter un véhicule d'urgence"""
    try:
        road = data.get('road')
        if road in simulation.roads:
            simulation.add_emergency_vehicle(road)
            print(f'🚑 Urgence route {road}')
        else:
            emit('notification', {'type': 'error', 'message': 'Route invalide'})
    except Exception as e:
        print(f'❌ Erreur urgence: {e}')

@socketio.on('adjust_traffic')
def handle_adjust_traffic(data):
    """Ajuster manuellement le trafic"""
    try:
        road = data.get('road')
        amount = data.get('amount', 0)
        if road in simulation.roads:
            simulation.adjust_traffic(road, amount)
            print(f'🚗 Trafic ajusté: {road} {amount:+d}')
    except Exception as e:
        print(f'❌ Erreur ajustement: {e}')

if __name__ == '__main__':
    print("🚀 Démarrage du serveur Traffic AI Simulation...")
    print("📍 URL: http://localhost:5000")
    print("📊 Firebase:", "✅ Connecté" if firebase_service and firebase_service.is_connected else "❌ Non connecté")
    print("🔧 Mode:", "Avec persistance" if firebase_service and firebase_service.is_connected else "Local uniquement")
    
    try:
        socketio.run(app, debug=True, host='0.0.0.0', port=5000, use_reloader=False)
    except Exception as e:
        print(f"❌ Erreur démarrage serveur: {e}")