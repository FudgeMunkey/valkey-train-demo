import React, { useState, useEffect } from 'react';
import { Canvas } from '@react-three/fiber';
import { Text } from '@react-three/drei';
import * as THREE from 'three';
import { useWebSocket } from '../hooks/useWebSocket';
import InfoPanel from './InfoPanel';
import StatsPanel from './StatsPanel';

interface Station {
  id: string;
  name: string;
  city: string;
  state: string;
  lat: number;
  lon: number;
  waitingTravellers?: number;
}

interface RouteSegment {
  from_station: string;
  to_station: string;
  from_coords: [number, number];
  to_coords: [number, number];
  distance: number;
  type?: string;
}

interface Route {
  id: string;
  name: string;
  description: string;
  total_distance: number;
  segment_count: number;
  segments: RouteSegment[];
}

interface Train {
  train_id: string;
  route_id: string;
  lat: number;
  lon: number;
  speed_kmh: number;
  current_segment: number;
  segment_progress: number;
  at_station: boolean;
  current_station: string;
  last_update: number;
}

interface Traveller {
  traveller_id: string;
  name: string;
  lat: number;
  lon: number;
  state: string;
  origin_station: string;
  destination_station: string;
  current_station: string;
  current_train: string;
  last_update: number;
}

interface SelectedEntity {
  type: 'train' | 'station' | 'traveller';
  id: string;
}

function Station3D({ station, onSelect, isSelected, travellers }: {
  station: Station;
  onSelect: (entity: SelectedEntity) => void;
  isSelected: boolean;
  travellers: Traveller[];
}) {
  // Australia bounds: 113°E to 154°E longitude, -44°S to -10°S latitude
  const lonRange = 154 - 113;
  const latRange = 44 - 10;
  const x = ((station.lon - 113) / lonRange) * 20 - 10;
  const y = ((station.lat + 44) / latRange) * 17 - 8.5;

  // Calculate waiting travellers at this station
  const waitingTravellers = travellers.filter(
    t => t.state === 'waiting_at_station' && t.current_station === station.id
  );

  const handleClick = (event: any) => {
    event.stopPropagation();
    console.log('Station clicked:', station.city);
    onSelect({
      type: 'station',
      id: station.id
    });
  };

  return (
    <group position={[x, y, 0.1]}>
      {/* Station background */}
      <mesh onClick={handleClick} onPointerOver={() => document.body.style.cursor = 'pointer'} onPointerOut={() => document.body.style.cursor = 'default'}>
        <circleGeometry args={[isSelected ? 0.25 : 0.2, 16]} />
        <meshBasicMaterial color={isSelected ? "#FFB6C1" : "#FF69B4"} />
      </mesh>

      {/* Station emoji */}
      <Text
        position={[0, 0, 0.01]}
        fontSize={isSelected ? 0.3 : 0.25}
        color="white"
        anchorX="center"
        anchorY="middle"
        onClick={handleClick}
        onPointerOver={() => document.body.style.cursor = 'pointer'}
        onPointerOut={() => document.body.style.cursor = 'default'}
      >
        🚉
      </Text>

      {/* Station name underneath */}
      <Text
        position={[0, -0.35, 0]}
        fontSize={0.2}
        color="#000000"
        anchorX="center"
        anchorY="middle"
        outlineWidth={0.03}
        outlineColor="#ffffff"
      >
        {station.city}
      </Text>

      {/* Traveller count above station */}
      {waitingTravellers.length > 0 && (
        <Text
          position={[0, 0.3, 0]}
          fontSize={0.18}
          color="#ffffff"
          anchorX="center"
          anchorY="middle"
          outlineWidth={0.03}
          outlineColor="#ff0000"
        >
          {waitingTravellers.length}
        </Text>
      )}
    </group>
  );
}

function convertCoords(lon: number, lat: number) {
  const lonRange = 154 - 113;
  const latRange = 44 - 10;
  const x = ((lon - 113) / lonRange) * 20 - 10;
  const y = ((lat + 44) / latRange) * 17 - 8.5;
  return [x, y];
}

function Train3D({ train, onSelect, isSelected, travellers }: {
  train: Train;
  onSelect: (entity: SelectedEntity) => void;
  isSelected: boolean;
  travellers: Traveller[];
}) {
  const [x, y] = convertCoords(train.lon, train.lat);

  // Calculate travellers on this train
  const travellerOnTrain = travellers.filter(
    t => t.state === 'on_train' && t.current_train === train.train_id
  );

  const handleClick = (event: any) => {
    event.stopPropagation();
    console.log('Train clicked:', train.train_id);
    onSelect({ type: 'train', id: train.train_id });
  };

  const baseColor = train.at_station ? "#ff0000" : "#00ff00";
  const selectedColor = isSelected ? "#ffff00" : baseColor;

  return (
    <group position={[x, y, 0.3]}>
      {/* Train background - cute rounded rectangle */}
      <mesh onClick={handleClick} onPointerOver={() => document.body.style.cursor = 'pointer'} onPointerOut={() => document.body.style.cursor = 'default'}>
        <boxGeometry args={isSelected ? [0.8, 0.5, 0.02] : [0.7, 0.45, 0.02]} />
        <meshBasicMaterial color={isSelected ? "#FFD700" : (train.at_station ? "#FF6B9D" : "#87CEEB")} />
      </mesh>

      {/* Train emoji */}
      <Text
        position={[0, 0, 0.02]}
        fontSize={isSelected ? 0.35 : 0.3}
        color="white"
        anchorX="center"
        anchorY="middle"
        onClick={handleClick}
        onPointerOver={() => document.body.style.cursor = 'pointer'}
        onPointerOut={() => document.body.style.cursor = 'default'}
      >
        🚂
      </Text>

      {/* Traveller count above train */}
      {travellerOnTrain.length > 0 && (
        <Text
          position={[0, 0.4, 0]}
          fontSize={0.2}
          color="#ffffff"
          anchorX="center"
          anchorY="middle"
          outlineWidth={0.03}
          outlineColor="#000000"
        >
          {travellerOnTrain.length}
        </Text>
      )}
    </group>
  );
}

function Traveller3D({ traveller, onSelect, isSelected }: {
  traveller: Traveller;
  onSelect: (entity: SelectedEntity) => void;
  isSelected: boolean;
}) {
  const [x, y] = convertCoords(traveller.lon, traveller.lat);

  const handleClick = (event: any) => {
    event.stopPropagation();
    console.log('Traveller clicked:', traveller.traveller_id);
    onSelect({ type: 'traveller', id: traveller.traveller_id });
  };

  // Color based on traveller state
  const getStateColor = (state: string) => {
    switch (state) {
      case 'spawning': return '#ffa500'; // Orange
      case 'walking_to_station': return '#0099ff'; // Blue
      case 'waiting_at_station': return '#ff6b6b'; // Red
      case 'on_train': return '#2ed573'; // Green
      case 'walking_to_final_destination': return '#9b59b6'; // Purple
      case 'completed': return '#7f8c8d'; // Gray
      default: return '#3498db'; // Default blue
    }
  };

  const baseColor = getStateColor(traveller.state);
  const selectedColor = isSelected ? "#ffff00" : baseColor;

  return (
    <group position={[x, y, 0.2]}>
      <mesh onClick={handleClick} onPointerOver={() => document.body.style.cursor = 'pointer'} onPointerOut={() => document.body.style.cursor = 'default'}>
        <sphereGeometry args={isSelected ? [0.025, 6, 6] : [0.015, 6, 6]} />
        <meshStandardMaterial color={selectedColor} />
      </mesh>
    </group>
  );
}

function RouteLines({ routes }: { routes: Route[] }) {
  return (
    <>
      {routes.map((route) =>
        route.segments.map((segment, index) => {
          const [fromX, fromY] = convertCoords(segment.from_coords[0], segment.from_coords[1]);
          const [toX, toY] = convertCoords(segment.to_coords[0], segment.to_coords[1]);

          const points = [
            new THREE.Vector3(fromX, fromY, 0.05),
            new THREE.Vector3(toX, toY, 0.05)
          ];

          const geometry = new THREE.BufferGeometry().setFromPoints(points);
          const color = '#2e7d32'; // All routes are train routes

          return (
            <line key={`${route.id}-${index}`}>
              <bufferGeometry attach="geometry" {...geometry} />
              <lineBasicMaterial attach="material" color={color} linewidth={2} />
            </line>
          );
        })
      )}
    </>
  );
}

function AustraliaOutline() {
  // Simplified Australia outline points (longitude, latitude)
  const australiaPoints = [
    [113, -10], [154, -10], [154, -44], [113, -44], [113, -10]
  ];

  const points = australiaPoints.map(([lon, lat]) => {
    const [x, y] = convertCoords(lon, lat);
    return new THREE.Vector3(x, y, 0);
  });

  const geometry = new THREE.BufferGeometry().setFromPoints(points);

  return (
    <line>
      <bufferGeometry attach="geometry" {...geometry} />
      <lineBasicMaterial attach="material" color="#2c5aa0" linewidth={2} />
    </line>
  );
}

export default function AustraliaMap() {
  const [stations, setStations] = useState<Station[]>([]);
  const [routes, setRoutes] = useState<Route[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedEntity, setSelectedEntity] = useState<SelectedEntity | null>(null);

  // Use WebSocket for real-time train and traveller updates
  const { trains, travellers, connectionStatus, messagesPerSecond, totalMessages } = useWebSocket('ws://localhost:5000/ws');

  // Debug: Log entities to console only when count changes
  useEffect(() => {
    console.log('Number of trains:', trains.length, 'Number of travellers:', travellers.length);
  }, [trains.length, travellers.length]);

  const handleEntitySelect = (entity: SelectedEntity) => {
    console.log('Entity selected:', entity);
    setSelectedEntity(entity);
  };

  const handleClosePanel = () => {
    setSelectedEntity(null);
  };

  const handleCanvasClick = (event: any) => {
    // Only deselect if we didn't click on a mesh (entity)
    if (event.intersections && event.intersections.length === 0) {
      console.log('Canvas background clicked - deselecting');
      setSelectedEntity(null);
    }
  };

  const isEntitySelected = (type: 'train' | 'station' | 'traveller', id: string) => {
    if (!selectedEntity || selectedEntity.type !== type) return false;
    return selectedEntity.id === id;
  };

  const getSelectedEntityData = (): { type: 'train' | 'station' | 'traveller'; data: Train | Station | Traveller } | null => {
    if (!selectedEntity) return null;

    if (selectedEntity.type === 'train') {
      const train = trains.find(t => t.train_id === selectedEntity.id);
      if (!train) return null;
      return {
        type: 'train',
        data: train
      };
    } else if (selectedEntity.type === 'traveller') {
      const traveller = travellers.find(t => t.traveller_id === selectedEntity.id);
      if (!traveller) return null;
      return {
        type: 'traveller',
        data: traveller
      };
    } else if (selectedEntity.type === 'station') {
      const station = stations.find(s => s.id === selectedEntity.id);
      if (!station) return null;

      // Calculate waiting travellers for this station
      const waitingTravellers = travellers.filter(
        t => t.state === 'waiting_at_station' && t.current_station === station.id
      );

      return {
        type: 'station',
        data: { ...station, waitingTravellers: waitingTravellers.length }
      };
    }

    return null;
  };

  useEffect(() => {
    const fetchInitialData = async () => {
      try {
        const [stationsResponse, routesResponse] = await Promise.all([
          fetch('/api/stations'),
          fetch('/api/routes')
        ]);

        if (!stationsResponse.ok) {
          throw new Error('Failed to fetch stations');
        }
        if (!routesResponse.ok) {
          throw new Error('Failed to fetch routes');
        }

        const stationsData = await stationsResponse.json();
        const routesData = await routesResponse.json();

        setStations(stationsData);
        setRoutes(routesData);
        setLoading(false);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unknown error');
        setLoading(false);
      }
    };

    fetchInitialData();
  }, []);

  if (loading) {
    return (
      <div style={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        height: '100vh',
        fontSize: '24px',
        flexDirection: 'column'
      }}>
        <div>Loading stations...</div>
        <div style={{ fontSize: '16px', marginTop: '10px', color: '#666' }}>
          WebSocket: {connectionStatus}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div style={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        height: '100vh',
        fontSize: '24px',
        color: 'red'
      }}>
        Error: {error}
      </div>
    );
  }

  const aspectRatio = window.innerWidth / window.innerHeight;
  const mapWidth = 20;
  const mapHeight = 17;
  const mapAspectRatio = mapWidth / mapHeight;

  let left, right, top, bottom;

  if (aspectRatio > mapAspectRatio) {
    // Screen is wider than map - fit to height
    const halfHeight = mapHeight / 2;
    const halfWidth = halfHeight * aspectRatio;
    left = -halfWidth;
    right = halfWidth;
    top = halfHeight;
    bottom = -halfHeight;
  } else {
    // Screen is taller than map - fit to width
    const halfWidth = mapWidth / 2;
    const halfHeight = halfWidth / aspectRatio;
    left = -halfWidth;
    right = halfWidth;
    top = halfHeight;
    bottom = -halfHeight;
  }

  return (
    <>
      <Canvas
        orthographic
        camera={{
          position: [0, 0, 1],
          zoom: 1,
          left,
          right,
          top,
          bottom,
          near: 0.1,
          far: 1000
        }}
        style={{ width: '100vw', height: '100vh' }}
      >
        <ambientLight intensity={0.8} />

        <mesh position={[0, 0, -0.1]} onClick={() => {
          console.log('Background clicked - deselecting');
          setSelectedEntity(null);
        }}>
          <planeGeometry args={[20, 17]} />
          <meshBasicMaterial color="#f0f8ff" />
        </mesh>

        <AustraliaOutline />
        <RouteLines routes={routes} />

        {stations.map((station) => (
          <Station3D
            key={station.id}
            station={station}
            onSelect={handleEntitySelect}
            isSelected={isEntitySelected('station', station.id)}
            travellers={travellers}
          />
        ))}

        {trains.map((train) => (
          <Train3D
            key={train.train_id}
            train={train}
            onSelect={handleEntitySelect}
            isSelected={isEntitySelected('train', train.train_id)}
            travellers={travellers}
          />
        ))}

        {travellers
          .filter(traveller => traveller.state !== 'waiting_at_station' && traveller.state !== 'completed' && traveller.state !== 'on_train')
          .map((traveller) => (
            <Traveller3D
              key={traveller.traveller_id}
              traveller={traveller}
              onSelect={handleEntitySelect}
              isSelected={isEntitySelected('traveller', traveller.traveller_id)}
            />
          ))}
      </Canvas>

      <InfoPanel
        selectedEntity={getSelectedEntityData()}
        onClose={handleClosePanel}
        travellers={travellers}
      />

      <StatsPanel
        stats={{
          routes: routes.length,
          trains,
          travellers,
          connectionStatus,
          messagesPerSecond,
          totalMessages
        }}
      />
    </>
  );
}