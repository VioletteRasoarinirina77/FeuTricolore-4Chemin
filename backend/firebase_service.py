import firebase_admin
from firebase_admin import credentials, db
import json
import time
import os
from datetime import datetime

class FirebaseService:
    def __init__(self, credential_path=None, database_url=None):
        self.db = None
        self.is_connected = False
        
        try:
            if not firebase_admin._apps:
                if credential_path and os.path.exists(credential_path):
                    cred = credentials.Certificate(credential_path)
                    firebase_admin.initialize_app(cred, {
                        'databaseURL': database_url or 'https://traffic-light-ai-system-default-rtdb.firebaseio.com/'
                    })
                    self.is_connected = True
                else:
                    # Utiliser les variables d'environnement
                    firebase_private_key = os.getenv('FIREBASE_PRIVATE_KEY')
                    
                    if firebase_private_key:
                        cred_dict = {
                            "type": "service_account",
                            "project_id": os.getenv('FIREBASE_PROJECT_ID', 'traffic-light-ai-system'),
                            "private_key_id": os.getenv('FIREBASE_PRIVATE_KEY_ID', ''),
                            "private_key": firebase_private_key.replace('\\n', '\n'),
                            "client_email": os.getenv('FIREBASE_CLIENT_EMAIL', ''),
                            "client_id": os.getenv('FIREBASE_CLIENT_ID', ''),
                            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                            "token_uri": "https://oauth2.googleapis.com/token",
                        }
                        cred = credentials.Certificate(cred_dict)
                        firebase_admin.initialize_app(cred, {
                            'databaseURL': database_url or 'https://traffic-light-ai-system-default-rtdb.firebaseio.com/'
                        })
                        self.is_connected = True
                    else:
                        # Mode sans authentification
                        firebase_admin.initialize_app(options={
                            'databaseURL': database_url or 'https://traffic-light-ai-system-default-rtdb.firebaseio.com/'
                        })
                        self.is_connected = True
            
            self.db = db.reference()
            print("✅ Firebase initialisé avec succès")
            
        except Exception as e:
            print(f"❌ Erreur initialisation Firebase: {e}")
            self.db = None
            self.is_connected = False
            print("⚠️  Mode développement sans Firebase activé")

    def _check_connection(self):
        """Vérifier si Firebase est connecté"""
        return self.is_connected and self.db is not None

    def start_simulation(self, initial_config=None):
        """Démarrer une nouvelle simulation dans Firebase"""
        if not self._check_connection():
            print("⚠️  Firebase non disponible - simulation en mode développement")
            return f"dev_simulation_{int(time.time())}"
            
        try:
            simulations_ref = self.db.child('simulations')
            new_simulation_ref = simulations_ref.push()
            simulation_id = new_simulation_ref.key
            
            simulation_data = {
                'id': simulation_id,
                'start_time': datetime.now().isoformat(),
                'end_time': None,
                'status': 'running',
                'duration_seconds': 0,
                'initial_config': initial_config or {
                    'phase_durations': {
                        'NS_GREEN': 30,
                        'EW_GREEN': 25,
                        'YELLOW': 5
                    },
                    'roads': ['N', 'S', 'E', 'W'],
                    'simulation_speed': 1.0,
                    'max_vehicles': 100,
                    'traffic_intensity': 'medium'
                },
                'current_data': {
                    'traffic_lights': {
                        'N': {'state': 'RED', 'timer': 0, 'color': '#ff0000'},
                        'S': {'state': 'RED', 'timer': 0, 'color': '#ff0000'},
                        'E': {'state': 'GREEN', 'timer': 30, 'color': '#00ff00'},
                        'W': {'state': 'GREEN', 'timer': 30, 'color': '#00ff00'}
                    },
                    'traffic_flow': {'N': 0, 'S': 0, 'E': 0, 'W': 0},
                    'current_phase': 'EW',
                    'performance_metrics': {
                        'total_vehicles_passed': 0,
                        'average_wait_time': 0,
                        'congestion_level': 0,
                        'emergency_events_handled': 0
                    }
                },
                'final_metrics': None,
                'advanced_metrics': None,
                'snapshots': {},
                'created_at': datetime.now().isoformat(),
                'updated_at': datetime.now().isoformat()
            }
            
            new_simulation_ref.set(simulation_data)
            print(f"✅ Simulation Firebase démarrée: {simulation_id}")
            return simulation_id
            
        except Exception as e:
            print(f"❌ Erreur démarrage simulation Firebase: {e}")
            return f"error_simulation_{int(time.time())}"

    def update_simulation_data(self, simulation_id, realtime_data):
        """Mettre à jour les données en temps réel de la simulation"""
        if not self._check_connection():
            return False
            
        try:
            # Vérifier que simulation_id est valide
            if not simulation_id or simulation_id.startswith(('dev_', 'error_')):
                return False
                
            simulation_ref = self.db.child(f'simulations/{simulation_id}')
            
            # Vérifier que la simulation existe
            existing_data = simulation_ref.get()
            if not existing_data:
                print(f"⚠️  Simulation {simulation_id} non trouvée dans Firebase")
                return False
            
            # Préparer les données
            updates = {
                'current_data': {
                    'traffic_lights': realtime_data.get('traffic_lights', {}),
                    'traffic_flow': realtime_data.get('traffic_flow', {}),
                    'current_phase': realtime_data.get('current_phase', 'EW'),
                    'performance_metrics': realtime_data.get('performance_metrics', {})
                },
                'updated_at': datetime.now().isoformat()
            }
            
            simulation_ref.update(updates)
            
            # Snapshot périodique (toutes les 60 secondes)
            if int(time.time()) % 60 == 0:
                self.add_snapshot(simulation_id, realtime_data)
                
            return True
            
        except Exception as e:
            print(f"❌ Erreur mise à jour simulation {simulation_id}: {e}")
            return False

    def add_snapshot(self, simulation_id, snapshot_data):
        """Ajouter un snapshot de progression"""
        if not self._check_connection():
            return None
            
        try:
            snapshot_ref = self.db.child(f'simulations/{simulation_id}/snapshots')
            new_snapshot_ref = snapshot_ref.push()
            snapshot_id = new_snapshot_ref.key
            
            snapshot = {
                'id': snapshot_id,
                'timestamp': datetime.now().isoformat(),
                'traffic_flow': snapshot_data.get('traffic_flow', {}),
                'performance_metrics': snapshot_data.get('performance_metrics', {}),
                'phase_durations': snapshot_data.get('phase_durations', {}),
                'current_phase': snapshot_data.get('current_phase', 'EW'),
                'traffic_lights': snapshot_data.get('traffic_lights', {}),
                'advanced_metrics': snapshot_data.get('advanced_metrics', {})
            }
            
            new_snapshot_ref.set(snapshot)
            return snapshot_id
            
        except Exception as e:
            print(f"❌ Erreur ajout snapshot: {e}")
            return None

    def stop_simulation(self, simulation_id, final_metrics=None, advanced_metrics=None):
        """Arrêter une simulation et sauvegarder les résultats finaux"""
        if not self._check_connection():
            print("⚠️  Firebase non disponible - arrêt simulation en mode développement")
            return True
            
        try:
            simulation_ref = self.db.child(f'simulations/{simulation_id}')
            
            # Récupérer les données actuelles
            simulation_data = simulation_ref.get()
            start_time = simulation_data.get('start_time') if simulation_data else None
            duration = 0
            
            if start_time:
                start_dt = datetime.fromisoformat(start_time)
                duration = int((datetime.now() - start_dt).total_seconds())
            
            updates = {
                'status': 'completed',
                'end_time': datetime.now().isoformat(),
                'duration_seconds': duration,
                'updated_at': datetime.now().isoformat()
            }
            
            if final_metrics:
                updates['final_metrics'] = final_metrics
            
            if advanced_metrics:
                updates['advanced_metrics'] = advanced_metrics
            elif final_metrics:
                # Calculer les métriques avancées automatiquement
                updates['advanced_metrics'] = {
                    'vehicles_per_minute': final_metrics.get('total_vehicles_passed', 0) / (duration / 60) if duration > 0 else 0,
                    'efficiency_score': max(0, 100 - (final_metrics.get('average_wait_time', 0) * 2)),
                    'simulation_duration': duration,
                    'peak_congestion': final_metrics.get('congestion_level', 0),
                    'average_efficiency': max(0, 100 - (final_metrics.get('average_wait_time', 0) * 1.5))
                }
            
            simulation_ref.update(updates)
            print(f"✅ Simulation Firebase arrêtée: {simulation_id}")
            return True
            
        except Exception as e:
            print(f"❌ Erreur arrêt simulation: {e}")
            return False

    def create_emergency_event(self, simulation_id, road):
        """Créer un événement d'urgence"""
        if not self._check_connection():
            print("⚠️  Firebase non disponible - événement urgence en mode développement")
            return f"dev_emergency_{int(time.time())}"
            
        try:
            events_ref = self.db.child('emergency_events')
            new_event_ref = events_ref.push()
            event_id = new_event_ref.key
            
            event = {
                'id': event_id,
                'simulation_id': simulation_id,
                'timestamp': datetime.now().isoformat(),
                'road': road,
                'type': 'ambulance',
                'priority': 'high',
                'handled': False,
                'response_time': 0,
                'impact_on_traffic': 0.3,
                'description': f"Véhicule d'urgence sur la route {road}"
            }
            
            new_event_ref.set(event)
            
            # Mettre à jour le compteur d'urgences
            self.increment_emergency_counter(simulation_id)
            
            print(f"✅ Événement urgence Firebase créé: {event_id}")
            return event_id
            
        except Exception as e:
            print(f"❌ Erreur création événement urgence: {e}")
            return None

    def increment_emergency_counter(self, simulation_id):
        """Incrémenter le compteur d'urgences"""
        if not self._check_connection():
            return
            
        try:
            metrics_ref = self.db.child(f'simulations/{simulation_id}/current_data/performance_metrics')
            current_metrics = metrics_ref.get() or {}
            
            new_count = current_metrics.get('emergency_events_handled', 0) + 1
            metrics_ref.update({'emergency_events_handled': new_count})
            
        except Exception as e:
            print(f"❌ Erreur incrémentation urgence: {e}")

    def get_simulation_history(self, limit=5):
        """Récupérer l'historique des simulations"""
        if not self._check_connection():
            print("⚠️  Firebase non disponible - historique vide")
            return {}
            
        try:
            simulations_ref = self.db.child('simulations')
            simulations = simulations_ref.order_by_child('created_at').limit_to_last(limit).get()
            return simulations or {}
            
        except Exception as e:
            print(f"❌ Erreur récupération historique: {e}")
            return {}

    def get_performance_stats(self):
        """Récupérer les statistiques de performance globales"""
        if not self._check_connection():
            print("⚠️  Firebase non disponible - statistiques par défaut")
            return {
                'total_simulations': 0,
                'total_vehicles': 0,
                'average_wait_time': 0,
                'best_performance': 0,
                'total_emergency_events': 0,
                'average_efficiency': 0
            }
            
        try:
            simulations_ref = self.db.child('simulations')
            all_simulations = simulations_ref.get() or {}
            
            completed_simulations = [
                sim for sim in all_simulations.values() 
                if sim.get('status') == 'completed' and sim.get('final_metrics')
            ]
            
            if not completed_simulations:
                return {
                    'total_simulations': 0,
                    'total_vehicles': 0,
                    'average_wait_time': 0,
                    'best_performance': 0,
                    'total_emergency_events': 0,
                    'average_efficiency': 0
                }
            
            total_wait_time = sum(sim['final_metrics'].get('average_wait_time', 0) for sim in completed_simulations)
            total_vehicles = sum(sim['final_metrics'].get('total_vehicles_passed', 0) for sim in completed_simulations)
            total_emergency_events = sum(sim['final_metrics'].get('emergency_events_handled', 0) for sim in completed_simulations)
            
            wait_times = [sim['final_metrics'].get('average_wait_time', float('inf')) for sim in completed_simulations]
            best_performance = min(wait_times) if wait_times else 0
            
            efficiency_scores = [sim.get('advanced_metrics', {}).get('efficiency_score', 0) for sim in completed_simulations]
            average_efficiency = sum(efficiency_scores) / len(efficiency_scores) if efficiency_scores else 0
            
            return {
                'total_simulations': len(completed_simulations),
                'total_vehicles': total_vehicles,
                'average_wait_time': total_wait_time / len(completed_simulations),
                'best_performance': best_performance,
                'total_emergency_events': total_emergency_events,
                'average_efficiency': average_efficiency
            }
            
        except Exception as e:
            print(f"❌ Erreur calcul statistiques: {e}")
            return {
                'total_simulations': 0,
                'total_vehicles': 0,
                'average_wait_time': 0,
                'best_performance': 0,
                'total_emergency_events': 0,
                'average_efficiency': 0
            }

    def delete_simulation(self, simulation_id):
        """Supprimer une simulation"""
        if not self._check_connection():
            print("⚠️  Firebase non disponible - suppression ignorée")
            return True
            
        try:
            self.db.child(f'simulations/{simulation_id}').delete()
            print(f"✅ Simulation supprimée: {simulation_id}")
            return True
        except Exception as e:
            print(f"❌ Erreur suppression simulation: {e}")
            return False