#!/usr/bin/env python3
"""
Generate train routes connecting all Australian stations
"""

import valkey
import json
import sys
from math import sqrt

def connect_to_valkey(host='localhost', port=6379, db=0):
    """Connect to Valkey server"""
    try:
        client = valkey.Valkey(host=host, port=port, db=db, decode_responses=True)
        client.ping()
        print(f"Connected to Valkey at {host}:{port}")
        return client
    except Exception as e:
        print(f"Failed to connect to Valkey: {e}")
        sys.exit(1)

def get_stations(client):
    """Get all stations from Valkey"""
    station_ids = client.smembers("stations:all")
    stations = []

    for station_id in station_ids:
        station_data = client.hgetall(f"station:{station_id}")
        if station_data:
            station_data['lat'] = float(station_data['lat'])
            station_data['lon'] = float(station_data['lon'])
            stations.append(station_data)

    return stations

def calculate_distance(station1, station2):
    """Calculate distance between two stations (simplified)"""
    lat_diff = station1['lat'] - station2['lat']
    lon_diff = station1['lon'] - station2['lon']
    return sqrt(lat_diff**2 + lon_diff**2)

def generate_main_route(stations):
    """Generate a single circular route connecting all stations once"""

    # Single circular route through all stations
    route_order = [
        'ADL',  # Adelaide (starting point)
        'GEE',  # Geelong
        'MEL',  # Melbourne
        'HOB',  # Hobart
        'CBR',  # Canberra
        'WOL',  # Wollongong
        'SYD',  # Sydney
        'NEW',  # Newcastle
        'GLD',  # Gold Coast
        'BNE',  # Brisbane
        'DRW',  # Darwin
        'PER',  # Perth
        'ADL'   # Back to Adelaide
    ]

    # Filter to only include stations we have
    station_ids = {s['id'] for s in stations}
    route_order = [sid for sid in route_order if sid in station_ids]

    # Create route segments
    route_segments = []
    for i in range(len(route_order) - 1):
        from_id = route_order[i]
        to_id = route_order[i + 1]

        from_station = next(s for s in stations if s['id'] == from_id)
        to_station = next(s for s in stations if s['id'] == to_id)

        segment = {
            'from_station': from_id,
            'to_station': to_id,
            'from_coords': [from_station['lon'], from_station['lat']],
            'to_coords': [to_station['lon'], to_station['lat']],
            'distance': calculate_distance(from_station, to_station)
        }
        route_segments.append(segment)

    return {
        'id': 'main_australian_route',
        'name': 'Main Australian Railway Route',
        'description': 'Primary route connecting all major Australian cities',
        'segments': route_segments,
        'total_distance': sum(seg['distance'] for seg in route_segments)
    }

def store_route(client, route):
    """Store route data in Valkey"""
    route_key = f"route:{route['id']}"

    # Store route metadata
    route_meta = {
        'id': route['id'],
        'name': route['name'],
        'description': route['description'],
        'total_distance': route['total_distance'],
        'segment_count': len(route['segments'])
    }
    client.hset(route_key, mapping=route_meta)

    # Store route segments
    for i, segment in enumerate(route['segments']):
        segment_key = f"route:{route['id']}:segment:{i}"
        segment_data = {
            'from_station': segment['from_station'],
            'to_station': segment['to_station'],
            'from_coords': json.dumps(segment['from_coords']),
            'to_coords': json.dumps(segment['to_coords']),
            'distance': segment['distance'],
            'type': 'train'
        }
        client.hset(segment_key, mapping=segment_data)

    # Add to routes index
    client.sadd("routes:all", route['id'])

    print(f"Stored route: {route['name']} with {len(route['segments'])} segments")

def main():
    """Main function"""
    print("Australian Route Generator")
    print("=" * 40)

    # Connect to Valkey
    client = connect_to_valkey()

    # Get stations
    stations = get_stations(client)
    print(f"Found {len(stations)} stations")

    # Generate main route
    main_route = generate_main_route(stations)
    print(f"Generated route with {len(main_route['segments'])} segments")
    print(f"Total distance: {main_route['total_distance']:.2f} degrees")

    # Store route
    store_route(client, main_route)

    # Verify
    stored_routes = client.smembers("routes:all")
    print(f"Total routes in database: {len(stored_routes)}")

    print("\nRoute generation complete!")

if __name__ == "__main__":
    main()