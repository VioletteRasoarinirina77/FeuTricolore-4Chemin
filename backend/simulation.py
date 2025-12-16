import time
import random
from collections import deque
from datetime import datetime

class TrafficSimulation:
    def __init__(self, firebase_service=None):
        self.roads = ['N', 'S', 'E', 'W']
        self.traffic_lights = {
            'N': {'state': 'RED', 'timer': 0, 'color': '#ff0000'},
            'S': {'state': 'RED', 'timer': 0, 'color': '#ff0000'},
            'E': {'state': 'GREEN', 'timer': 30, 'color': '#00ff00'},
            'W': {'state': 'GREEN', 'timer': 30, 'color': '#00ff00'}
        }
        self.traffic_flow = {road: random.randint(5, 20) for road in self.roads}
        self.historical_data = {road: deque(maxlen=100) for road in self.roads}
        self.emergency_vehicles = {road: False for road in self.roads}
        self.is_running = False
        self.simulation_speed = 1
        self.last_update = time.time()
        self.firebase_service = firebase_service
        self.current_simulation_id = None
        
        # Paramètres IA
        self.phase_durations = {'NS_GREEN': 30, 'EW_GREEN': 30, 'YELLOW': 5}
        self.current_phase = 'EW'
        self.performance_metrics = {
            'total_vehicles_passed': 0,
            'average_wait_time': 0,
            'congestion_level': 0,
            'emergency_events_handled': 0
        }
        
        # Statistiques avancées
        self.simulation_start_time = None
        self.vehicles_per_minute = 0
        self.efficiency_score = 0
        
        # Initialiser les données historiques
        for road in self.roads:
            self.historical_data[road].extend([self.traffic_flow[road]] * 50)
        
        print("✅ Simulation initialisée")

    def start_simulation(self):
        """Démarrer la simulation"""
        if self.is_running:
            print("⚠️  Simulation déjà en cours")
            return
            
        self.is_running = True
        self.simulation_start_time = time.time()
        self.last_update = time.time()
        
        # Réinitialiser les métriques
        self.performance_metrics = {
            'total_vehicles_passed': 0,
            'average_wait_time': 0,
            'congestion_level': 0,
            'emergency_events_handled': 0
        }
        
        print("🚦 Simulation démarrée")
        
        # Sauvegarder dans Firebase si disponible
        if self.firebase_service:
            try:
                initial_config = {
                    'phase_durations': self.phase_durations,
                    'roads': self.roads,
                    'simulation_speed': self.simulation_speed
                }
                self.current_simulation_id = self.firebase_service.start_simulation(initial_config)
                print(f"🔥 Simulation Firebase créée: {self.current_simulation_id}")
            except Exception as e:
                print(f"⚠️  Erreur Firebase démarrage: {e}")
                self.current_simulation_id = None

    def stop_simulation(self):
        """Arrêter la simulation"""
        if not self.is_running:
            print("⚠️  Simulation déjà arrêtée")
            return
            
        self.is_running = False
        print("🛑 Simulation arrêtée")
        
        # Sauvegarder dans Firebase si disponible
        if self.firebase_service and self.current_simulation_id:
            try:
                final_metrics = {
                    'total_vehicles_passed': self.performance_metrics['total_vehicles_passed'],
                    'average_wait_time': self.performance_metrics['average_wait_time'],
                    'congestion_level': self.performance_metrics['congestion_level'],
                    'emergency_events_handled': self.performance_metrics['emergency_events_handled']
                }
                
                self.firebase_service.stop_simulation(self.current_simulation_id, final_metrics)
                print("🔥 Données sauvegardées dans Firebase")
            except Exception as e:
                print(f"⚠️  Erreur Firebase arrêt: {e}")
        
        self.current_simulation_id = None

    def set_simulation_speed(self, speed):
        """Changer la vitesse de simulation"""
        self.simulation_speed = max(0.1, min(10, speed))  # Limiter entre 0.1x et 10x
        print(f"⚡ Vitesse simulation: {self.simulation_speed}x")

    def update(self):
        """Mettre à jour la simulation"""
        if not self.is_running:
            return
        
        current_time = time.time()
        elapsed = current_time - self.last_update
        
        if elapsed >= (1.0 / self.simulation_speed):
            try:
                self._update_traffic()
                self._ai_decision()
                self._update_lights()
                self._update_metrics()
                
                # Mettre à jour Firebase si disponible (silencieux en cas d'erreur)
                if self.firebase_service and self.current_simulation_id:
                    try:
                        self.firebase_service.update_simulation_data(
                            self.current_simulation_id, 
                            self.get_simulation_data()
                        )
                    except Exception as e:
                        # Erreur silencieuse - ne pas arrêter la simulation
                        pass
                    
                self.last_update = current_time
            except Exception as e:
                print(f"❌ Erreur critique simulation: {e}")

    def _update_traffic(self):
        """Mettre à jour le trafic"""
        for road in self.roads:
            # Probabilité d'arrivée basée sur l'heure simulée
            time_factor = self._get_time_factor()
            arrival_rate = random.randint(0, int(3 * time_factor))
            
            self.traffic_flow[road] += arrival_rate
            
            # Réduction du trafic quand feu vert
            if self.traffic_lights[road]['state'] == 'GREEN' and self.traffic_flow[road] > 0:
                vehicles_passing = min(random.randint(2, 4), self.traffic_flow[road])
                self.traffic_flow[road] -= vehicles_passing
                self.performance_metrics['total_vehicles_passed'] += vehicles_passing
            
            self.historical_data[road].append(self.traffic_flow[road])

    def _get_time_factor(self):
        """Facteur temporel pour simulation réaliste"""
        simulated_minute = int(time.time()) % 3600
        if 15 <= simulated_minute <= 45:  # Heure de pointe
            return 1.8
        else:  # Heure creuse
            return 0.6

    def _ai_decision(self):
        """IA pour ajuster les durées des feux"""
        total_traffic = sum(self.traffic_flow.values())
        
        if total_traffic == 0:
            return
        
        ns_traffic = self.traffic_flow['N'] + self.traffic_flow['S']
        ew_traffic = self.traffic_flow['E'] + self.traffic_flow['W']
        
        traffic_ratio = ns_traffic / (ew_traffic + 0.001)
        
        # Adaptation dynamique
        base_duration = 20
        max_duration = 60
        
        if traffic_ratio > 2.0:
            new_ns = min(max_duration, base_duration * 1.8)
            new_ew = max(10, base_duration * 0.5)
        elif traffic_ratio > 1.5:
            new_ns = min(max_duration, base_duration * 1.4)
            new_ew = max(15, base_duration * 0.7)
        elif traffic_ratio < 0.5:
            new_ew = min(max_duration, base_duration * 1.8)
            new_ns = max(10, base_duration * 0.5)
        elif traffic_ratio < 0.67:
            new_ew = min(max_duration, base_duration * 1.4)
            new_ns = max(15, base_duration * 0.7)
        else:
            new_ns = new_ew = 30
        
        self.phase_durations['NS_GREEN'] = int(new_ns)
        self.phase_durations['EW_GREEN'] = int(new_ew)

    def _update_lights(self):
        """Mettre à jour les feux tricolores"""
        for road, light in self.traffic_lights.items():
            light['timer'] -= 1
            
            if light['timer'] <= 0:
                if light['state'] == 'GREEN':
                    light['state'] = 'YELLOW'
                    light['color'] = '#ffff00'
                    light['timer'] = self.phase_durations['YELLOW']
                elif light['state'] == 'YELLOW':
                    light['state'] = 'RED'
                    light['color'] = '#ff0000'
                    self._switch_phase()

    def _switch_phase(self):
        """Changer de phase (NS ↔ EW)"""
        if self.current_phase == 'EW':
            self.traffic_lights['N']['state'] = 'GREEN'
            self.traffic_lights['S']['state'] = 'GREEN'
            self.traffic_lights['N']['color'] = '#00ff00'
            self.traffic_lights['S']['color'] = '#00ff00'
            self.traffic_lights['N']['timer'] = self.phase_durations['NS_GREEN']
            self.traffic_lights['S']['timer'] = self.phase_durations['NS_GREEN']
            self.current_phase = 'NS'
        else:
            self.traffic_lights['E']['state'] = 'GREEN'
            self.traffic_lights['W']['state'] = 'GREEN'
            self.traffic_lights['E']['color'] = '#00ff00'
            self.traffic_lights['W']['color'] = '#00ff00'
            self.traffic_lights['E']['timer'] = self.phase_durations['EW_GREEN']
            self.traffic_lights['W']['timer'] = self.phase_durations['EW_GREEN']
            self.current_phase = 'EW'

    def _update_metrics(self):
        """Mettre à jour les métriques de performance"""
        total_vehicles = sum(self.traffic_flow.values())
        max_capacity = 200
        
        # Niveau de congestion
        self.performance_metrics['congestion_level'] = min(100, (total_vehicles / max_capacity) * 100)
        
        # Temps d'attente moyen (estimation)
        total_wait = sum(self.traffic_flow.values()) * 0.5
        if total_vehicles > 0:
            self.performance_metrics['average_wait_time'] = total_wait / total_vehicles
        
        # Score d'efficacité
        if self.simulation_start_time:
            elapsed_time = time.time() - self.simulation_start_time
            if elapsed_time > 0:
                self.vehicles_per_minute = (self.performance_metrics['total_vehicles_passed'] / elapsed_time) * 60
                congestion_penalty = max(0, self.performance_metrics['congestion_level'] - 50)
                self.efficiency_score = max(0, self.vehicles_per_minute - congestion_penalty)

    def add_emergency_vehicle(self, road):
        """Ajouter un véhicule d'urgence"""
        if road not in self.roads:
            return
            
        self.emergency_vehicles[road] = True
        self.performance_metrics['emergency_events_handled'] += 1
        
        print(f"🚑 Véhicule urgence route {road}")
        
        # Sauvegarder dans Firebase si disponible
        if self.firebase_service and self.current_simulation_id:
            try:
                self.firebase_service.create_emergency_event(self.current_simulation_id, road)
            except Exception as e:
                print(f"⚠️  Erreur Firebase urgence: {e}")
        
        # Forcer le feu vert pour la route d'urgence
        for r in self.roads:
            if r == road:
                self.traffic_lights[r]['state'] = 'GREEN'
                self.traffic_lights[r]['color'] = '#00ff00'
                self.traffic_lights[r]['timer'] = 15
            else:
                self.traffic_lights[r]['state'] = 'RED'
                self.traffic_lights[r]['color'] = '#ff0000'
                self.traffic_lights[r]['timer'] = 15

    def adjust_traffic(self, road, amount):
        """Ajuster manuellement le trafic"""
        if road in self.traffic_flow:
            self.traffic_flow[road] = max(0, self.traffic_flow[road] + amount)

    def get_simulation_data(self):
        """Obtenir les données de simulation pour l'interface"""
        return {
            'traffic_lights': self.traffic_lights,
            'traffic_flow': self.traffic_flow,
            'phase_durations': self.phase_durations,
            'current_phase': self.current_phase,
            'historical_data': {k: list(v) for k, v in self.historical_data.items()},
            'performance_metrics': self.performance_metrics,
            'advanced_metrics': {
                'vehicles_per_minute': self.vehicles_per_minute,
                'efficiency_score': self.efficiency_score,
                'simulation_duration': time.time() - self.simulation_start_time if self.simulation_start_time else 0
            },
            'is_running': self.is_running,
            'simulation_speed': self.simulation_speed
        }