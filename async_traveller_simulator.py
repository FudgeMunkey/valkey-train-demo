#!/usr/bin/env python3
"""
High-Performance Async Traveller Simulator - Handles thousands of travellers efficiently
Matches the exact logic from the original traveller_simulator.py
"""

import asyncio
import valkey.asyncio as aioredis
import json
import time
import sys
import math
import uuid
import signal
import random
from typing import List, Dict, Tuple, Set
from dataclasses import dataclass, asdict
from collections import defaultdict
from faker import Faker

# Create faker instances for different locales to ensure diversity
FAKER_LOCALES = [
    'en_US', 'en_GB', 'es_ES', 'es_MX', 'fr_FR', 'de_DE', 'it_IT', 'pt_BR',
    'ru_RU', 'zh_CN', 'ja_JP', 'ko_KR', 'ar_SA', 'hi_IN', 'th_TH', 'vi_VN',
    'pl_PL', 'nl_NL', 'sv_SE', 'no_NO', 'da_DK', 'fi_FI', 'he_IL', 'tr_TR', 'fa_IR'
]

# Create faker instances for all locales
fakers = [Faker(locale) for locale in FAKER_LOCALES]

def generate_diverse_name():
    """Generate a diverse name using random locale"""
    faker_instance = random.choice(fakers)
    return faker_instance.name()

@dataclass
class Traveller:
    traveller_id: str
    name: str
    lat: float
    lon: float
    state: str  # spawning, walking_to_station, waiting_at_station, on_train, walking_to_final_destination, completed
    origin_station: str
    destination_station: str
    current_station: str
    current_train: str
    current_target_station: str
    last_update: int
    speed_kmh: float = 1000.0  # Fast travel speed like original
    journey_stations: List[str] = None
    current_journey_index: int = 0
    final_destination_lat: float = 0.0  # Final location near destination station
    final_destination_lon: float = 0.0  # Final location near destination station
    running: bool = True
    journeys_completed: int = 0  # Track total completed journeys

    def __post_init__(self):
        if self.journey_stations is None:
            self.journey_stations = []

class AsyncTravellerSimulator:
    def __init__(self, num_travellers: int = 1000):
        self.num_travellers = num_travellers
        self.travellers: Dict[str, Traveller] = {}
        self.stations: Dict[str, Dict] = {}
        self.routes: Dict[str, Dict] = {}

        # Performance optimizations
        self.batch_size = 50  # Smaller batches for better responsiveness
        self.update_interval = 1.0  # Update every 1 second like original
        self.valkey_client = None

        # Station location cache
        self.station_locations: Dict[str, Tuple[float, float]] = {}


        # Running state
        self.running = True

    async def connect_to_valkey(self):
        """Connect to Valkey with async client"""
        try:
            self.valkey_client = aioredis.from_url("redis://localhost:6379", decode_responses=True)
            await self.valkey_client.ping()
            print("✅ Connected to Valkey")
            return True
        except Exception as e:
            print(f"❌ Failed to connect to Valkey: {e}")
            return False

    async def load_stations(self):
        """Load all stations from Valkey"""
        try:
            station_ids = await self.valkey_client.smembers("stations:all")

            for station_id in station_ids:
                station_data = await self.valkey_client.hgetall(f"station:{station_id}")
                if station_data:
                    station_data['lat'] = float(station_data['lat'])
                    station_data['lon'] = float(station_data['lon'])
                    self.stations[station_id] = station_data
                    self.station_locations[station_id] = (station_data['lat'], station_data['lon'])

            print(f"✅ Loaded {len(self.stations)} stations")
            return len(self.stations) > 0

        except Exception as e:
            print(f"❌ Error loading stations: {e}")
            return False


    def get_random_stations(self) -> Tuple[str, str]:
        """Get random origin and destination stations"""
        station_ids = list(self.stations.keys())
        if len(station_ids) < 2:
            return None, None

        origin = random.choice(station_ids)
        destination = random.choice([s for s in station_ids if s != origin])
        return origin, destination

    def spawn_traveller_near_station(self, traveller_id: str, station_id: str) -> Traveller:
        """Spawn traveller near a specific station (matching original logic)"""
        if station_id not in self.station_locations:
            return None

        base_lat, base_lon = self.station_locations[station_id]

        # Spawn within 0.5 degrees of the station (roughly 50km) - matching original
        lat = base_lat + random.uniform(-0.5, 0.5)
        lon = base_lon + random.uniform(-0.5, 0.5)

        # Get destination station
        destination_id = random.choice([s for s in self.stations.keys() if s != station_id])

        traveller = Traveller(
            traveller_id=traveller_id,
            name=generate_diverse_name(),
            lat=lat,
            lon=lon,
            state="walking_to_station",  # Start walking to origin station
            origin_station=station_id,
            destination_station=destination_id,
            current_station="",
            current_train="",
            current_target_station=station_id,
            last_update=int(time.time()),
            speed_kmh=1000.0,  # Fast speed like original
            journey_stations=[station_id],  # Will be expanded with route planning
            current_journey_index=0,
            running=True
        )

        return traveller

    def plan_journey(self, traveller: Traveller, destination_station_id: str):
        """Plan a journey to destination station (matching original logic)"""
        try:
            traveller.destination_station = destination_station_id

            # Set final destination location near the destination station
            if destination_station_id in self.station_locations:
                base_lat, base_lon = self.station_locations[destination_station_id]

                # Create circular distribution around station (more realistic)
                # Most travellers end up close to station, some further away
                max_radius_degrees = 0.5  # ~11km max radius (more reasonable)

                # Use uniform random distribution for distance
                distance = random.uniform(0, max_radius_degrees)

                # Random angle for circular distribution
                angle = random.uniform(0, 2 * math.pi)

                # Convert polar to cartesian coordinates
                traveller.final_destination_lat = base_lat + distance * math.cos(angle)
                traveller.final_destination_lon = base_lon + distance * math.sin(angle)

            # For now, simple direct journey (we can make this smarter later)
            if traveller.origin_station != destination_station_id:
                traveller.journey_stations = [traveller.origin_station, destination_station_id]
            else:
                traveller.journey_stations = [traveller.origin_station]
                traveller.state = "completed"
                traveller.running = False

        except Exception as e:
            print(f"Error planning journey for {traveller.traveller_id}: {e}")

    def start_new_journey(self, traveller: Traveller):
        """Start a new journey from current location to a random different station"""
        try:
            # Current location becomes the new origin
            station_ids = list(self.stations.keys())
            if len(station_ids) < 2:
                return

            # Find nearest station to current location (this becomes new origin)
            nearest_station = self.find_nearest_station(traveller.lat, traveller.lon)
            if not nearest_station:
                return

            # Choose random destination different from current origin
            available_destinations = [s for s in station_ids if s != nearest_station]
            if not available_destinations:
                return

            new_destination = random.choice(available_destinations)

            # Update traveller for new journey
            traveller.origin_station = nearest_station
            traveller.current_target_station = nearest_station
            traveller.state = "walking_to_station"

            # Plan the new journey
            self.plan_journey(traveller, new_destination)

            print(f"🔄 Traveller {traveller.traveller_id} ({traveller.name}) new journey: {nearest_station} -> {new_destination}")

        except Exception as e:
            print(f"Error starting new journey for {traveller.traveller_id}: {e}")

    def find_nearest_station(self, lat: float, lon: float) -> str:
        """Find the nearest station to given coordinates"""
        nearest_station = None
        min_distance = float('inf')

        for station_id, (station_lat, station_lon) in self.station_locations.items():
            distance = math.sqrt((lat - station_lat)**2 + (lon - station_lon)**2)
            if distance < min_distance:
                min_distance = distance
                nearest_station = station_id

        return nearest_station

    def serialize_traveller_data(self, traveller: Traveller) -> Dict:
        """Convert traveller to Valkey-compatible format"""
        data = asdict(traveller)
        # Convert list to JSON string for Valkey storage
        if 'journey_stations' in data and data['journey_stations']:
            data['journey_stations'] = json.dumps(data['journey_stations'])
        else:
            data['journey_stations'] = "[]"

        # Convert boolean to string for Valkey
        if 'running' in data:
            data['running'] = str(data['running']).lower()

        return data

    async def spawn_travellers(self):
        """Spawn all travellers efficiently"""
        print(f"🚀 Spawning {self.num_travellers} travellers...")

        station_ids = list(self.stations.keys())
        if not station_ids:
            print("❌ No stations available")
            return

        # Spawn travellers in batches
        for i in range(0, self.num_travellers, self.batch_size):
            batch_end = min(i + self.batch_size, self.num_travellers)
            batch_travellers = []

            for j in range(i, batch_end):
                traveller_id = f"traveller_{j:06d}"
                origin_station = random.choice(station_ids)
                # Choose random destination different from origin
                destination_station = random.choice([s for s in station_ids if s != origin_station])
                traveller = self.spawn_traveller_near_station(traveller_id, origin_station)

                if traveller:
                    # Plan journey for this traveller
                    self.plan_journey(traveller, destination_station)
                    self.travellers[traveller_id] = traveller
                    batch_travellers.append(traveller)

            # Batch register with Valkey
            if batch_travellers:
                await self.batch_register_travellers(batch_travellers)

            # Small delay between batches
            await asyncio.sleep(0.01)

        print(f"✅ Spawned {len(self.travellers)} travellers")

    async def batch_register_travellers(self, travellers: List[Traveller]):
        """Register multiple travellers with Valkey in a single operation"""
        try:
            pipe = self.valkey_client.pipeline()

            for traveller in travellers:
                # Add to active set
                pipe.sadd("travellers:active", traveller.traveller_id)

                # Store traveller data with proper serialization
                traveller_data = self.serialize_traveller_data(traveller)
                pipe.hset(f"traveller:{traveller.traveller_id}", mapping=traveller_data)

                # Publish initial position
                pipe.publish("traveller:positions", json.dumps(traveller_data))

            await pipe.execute()

        except Exception as e:
            print(f"❌ Error batch registering travellers: {e}")

    def move_towards_target(self, traveller: Traveller, time_delta: float):
        """Move towards current target station (matching original logic)"""
        if not traveller.current_target_station or traveller.state != "walking_to_station":
            return

        if traveller.current_target_station not in self.station_locations:
            return

        target_lat, target_lon = self.station_locations[traveller.current_target_station]

        # Calculate direction
        lat_diff = target_lat - traveller.lat
        lon_diff = target_lon - traveller.lon
        distance = math.sqrt(lat_diff**2 + lon_diff**2)

        # Check if arrived at station (within 0.001 degrees ~ 100m) - matching original
        if distance < 0.001:
            self.arrive_at_station(traveller)
            return

        # Move towards target
        if distance > 0:
            speed_deg_per_sec = traveller.speed_kmh / 111000  # Convert km/h to degrees/second
            move_distance = speed_deg_per_sec * time_delta
            move_ratio = min(move_distance / distance, 1.0)

            traveller.lat += lat_diff * move_ratio
            traveller.lon += lon_diff * move_ratio

    def move_towards_final_destination(self, traveller: Traveller, time_delta: float):
        """Move towards final destination location (near destination station)"""
        if traveller.state != "walking_to_final_destination":
            return

        # Calculate direction to final destination
        lat_diff = traveller.final_destination_lat - traveller.lat
        lon_diff = traveller.final_destination_lon - traveller.lon
        distance = math.sqrt(lat_diff**2 + lon_diff**2)

        # Check if arrived at final destination (within 0.001 degrees ~ 100m)
        if distance < 0.001:
            # Increment journey completion counter
            traveller.journeys_completed += 1
            print(f"🎯 Traveller {traveller.traveller_id} ({traveller.name}) completed journey #{traveller.journeys_completed}! Starting new journey...")
            self.start_new_journey(traveller)
            return

        # Move towards final destination
        if distance > 0:
            speed_deg_per_sec = traveller.speed_kmh / 111000  # Convert km/h to degrees/second
            move_distance = speed_deg_per_sec * time_delta
            move_ratio = min(move_distance / distance, 1.0)

            traveller.lat += lat_diff * move_ratio
            traveller.lon += lon_diff * move_ratio

    def arrive_at_station(self, traveller: Traveller):
        """Handle arrival at target station (matching original logic)"""
        traveller.current_station = traveller.current_target_station
        traveller.state = "waiting_at_station"

        # Check if this is the destination - start walking to final location
        if traveller.current_target_station == traveller.destination_station:
            traveller.state = "walking_to_final_destination"

    async def check_for_trains(self, traveller: Traveller):
        """Check if any trains are at this station and decide whether to board"""
        if traveller.state != "waiting_at_station" or not traveller.current_station:
            return

        try:
            # Get all active trains
            active_trains = await self.valkey_client.smembers("trains:active")

            for train_id in active_trains:
                train_data = await self.valkey_client.hgetall(f"train:{train_id}")
                if not train_data:
                    continue

                # Check if train is at this station
                if (train_data.get('at_station') == 'true' and
                    train_data.get('current_station') == traveller.current_station):

                    # For now, always board the first available train (matching original)
                    self.board_train(traveller, train_id)
                    break

        except Exception as e:
            pass  # Silently handle errors like original

    def board_train(self, traveller: Traveller, train_id: str):
        """Board a train (matching original logic)"""
        traveller.current_train = train_id
        traveller.state = "on_train"
        traveller.current_station = ""  # No longer at station

    async def check_train_arrival(self, traveller: Traveller):
        """Check if we should get off the train (matching original logic)"""
        if traveller.state != "on_train" or not traveller.current_train:
            return

        try:
            train_data = await self.valkey_client.hgetall(f"train:{traveller.current_train}")
            if not train_data:
                # Train disappeared, get off
                self.get_off_train(traveller)
                return

            # Update position to match train (matching original logic)
            traveller.lat = float(train_data['lat'])
            traveller.lon = float(train_data['lon'])

            # Check if train has arrived at a station
            if train_data.get('at_station') == 'true':
                current_station = train_data.get('current_station')

                if current_station == traveller.destination_station:
                    # Arrived at destination station - now walk to final location
                    self.get_off_train(traveller, current_station)
                    traveller.state = "walking_to_final_destination"
                # Note: For now, we only support direct journeys
                # TODO: Add logic for multi-leg journeys and transfers

        except Exception as e:
            pass  # Silently handle errors like original

    def get_off_train(self, traveller: Traveller, station_id: str = ""):
        """Get off train (matching original logic)"""
        traveller.current_train = ""
        traveller.current_station = station_id

        # Position traveller at station coordinates, not train coordinates
        if station_id and station_id in self.station_locations:
            station_lat, station_lon = self.station_locations[station_id]
            traveller.lat = station_lat
            traveller.lon = station_lon

        traveller.state = "waiting_at_station"  # Default to waiting

    async def update_traveller(self, traveller: Traveller, time_delta: float):
        """Update a single traveller based on their state (matching original logic)"""
        if not traveller.running or traveller.state == "completed":
            return False

        # Update based on state
        if traveller.state == "walking_to_station":
            self.move_towards_target(traveller, time_delta)

        elif traveller.state == "waiting_at_station":
            await self.check_for_trains(traveller)

        elif traveller.state == "on_train":
            await self.check_train_arrival(traveller)

        elif traveller.state == "walking_to_final_destination":
            self.move_towards_final_destination(traveller, time_delta)

        traveller.last_update = int(time.time())
        return True

    async def update_travellers_batch(self, travellers: List[Traveller], time_delta: float):
        """Update a batch of travellers and their Valkey data"""
        updates = []
        publishes = []

        for traveller in travellers:
            was_active = await self.update_traveller(traveller, time_delta)

            # Always update if active (like original does)
            if was_active:
                traveller_data = self.serialize_traveller_data(traveller)
                updates.append((f"traveller:{traveller.traveller_id}", traveller_data))
                publishes.append(("traveller:positions", traveller_data))

        # Batch update Valkey
        if updates:
            await self.batch_update_valkey(updates, publishes)

    async def batch_update_valkey(self, updates: List[Tuple[str, Dict]], publishes: List[Tuple[str, Dict]]):
        """Batch update Valkey with traveller data"""
        try:
            pipe = self.valkey_client.pipeline()

            # Hash updates
            for key, data in updates:
                pipe.hset(key, mapping=data)

            # Publishes
            for channel, data in publishes:
                pipe.publish(channel, json.dumps(data))

            await pipe.execute()

        except Exception as e:
            print(f"❌ Error batch updating Valkey: {e}")

    async def simulation_loop(self):
        """Main simulation loop"""
        print(f"🔄 Starting simulation loop for {len(self.travellers)} travellers")

        last_update = time.time()
        update_count = 0

        while self.running:
            current_time = time.time()
            time_delta = current_time - last_update

            # Filter active travellers
            active_travellers = [t for t in self.travellers.values() if t.running]

            if not active_travellers:
                print("✅ No active travellers remaining!")
                break

            # Process travellers in batches
            tasks = []
            for i in range(0, len(active_travellers), self.batch_size):
                batch = active_travellers[i:i + self.batch_size]
                task = self.update_travellers_batch(batch, time_delta)
                tasks.append(task)

            # Execute all batches concurrently
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

            update_count += 1
            if update_count % 10 == 0:  # Log every 10 updates
                active_count = len(active_travellers)
                walking_to_station_count = len([t for t in active_travellers if t.state == "walking_to_station"])
                waiting_count = len([t for t in active_travellers if t.state == "waiting_at_station"])
                on_train_count = len([t for t in active_travellers if t.state == "on_train"])
                walking_to_destination_count = len([t for t in active_travellers if t.state == "walking_to_final_destination"])

                print(f"📊 Total Active: {active_count}")
                print(f"    🔵 Walking to station: {walking_to_station_count}")
                print(f"    🔴 Waiting: {waiting_count}")
                print(f"    🟢 On train: {on_train_count}")
                print(f"    🟣 Walking to destination: {walking_to_destination_count}")

            last_update = current_time

            # Sleep for remaining time to maintain update interval
            elapsed = time.time() - current_time
            sleep_time = max(0, self.update_interval - elapsed)
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)

    async def cleanup(self):
        """Clean up resources"""
        print("🧹 Cleaning up...")

        if self.valkey_client:
            # Remove all travellers from active set
            pipe = self.valkey_client.pipeline()

            for traveller_id in self.travellers.keys():
                pipe.srem("travellers:active", traveller_id)
                pipe.delete(f"traveller:{traveller_id}")

            try:
                await pipe.execute()
                await self.valkey_client.close()
            except Exception as e:
                print(f"❌ Error during cleanup: {e}")

        print("✅ Cleanup complete")

    async def run(self):
        """Main run method"""
        try:
            # Initialize
            if not await self.connect_to_valkey():
                return

            if not await self.load_stations():
                return

            # Spawn travellers
            await self.spawn_travellers()

            # Run simulation
            await self.simulation_loop()

        except KeyboardInterrupt:
            print("\n🛑 Received interrupt signal")
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
        finally:
            self.running = False
            await self.cleanup()

def signal_handler(signum, frame):
    """Handle interrupt signals"""
    print(f"\n🛑 Received signal {signum}")
    global simulation_running
    simulation_running = False

async def main():
    """Main entry point"""
    global simulation_running
    simulation_running = True

    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Get number of travellers from command line
    num_travellers = 1000
    if len(sys.argv) > 1:
        try:
            num_travellers = int(sys.argv[1])
        except ValueError:
            print("❌ Invalid number of travellers. Using default: 1000")

    print(f"🚀 Starting Async Traveller Simulator with {num_travellers} travellers")

    # Create and run simulator
    simulator = AsyncTravellerSimulator(num_travellers)

    # Run until stopped
    while simulation_running:
        try:
            await simulator.run()
            break
        except Exception as e:
            print(f"❌ Simulator error: {e}")
            await asyncio.sleep(1)
            if not simulation_running:
                break

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")