import { useEffect, useRef, useState, useCallback } from 'react';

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

interface WebSocketMessage {
  type: string;
  data?: any;
}

export const useWebSocket = (url: string) => {
  const [trains, setTrains] = useState<Train[]>([]);
  const [travellers, setTravellers] = useState<Traveller[]>([]);
  const [connectionStatus, setConnectionStatus] = useState<'connecting' | 'connected' | 'disconnected'>('disconnected');
  const ws = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  // High-performance entity storage using Maps
  const trainsMapRef = useRef<Map<string, Train>>(new Map());
  const travellersMapRef = useRef<Map<string, Traveller>>(new Map());

  // Message buffering for batched updates
  const pendingTrainUpdates = useRef<Set<string>>(new Set());
  const pendingTravellerUpdates = useRef<Set<string>>(new Set());
  const updateTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  // Message rate tracking
  const [messagesPerSecond, setMessagesPerSecond] = useState<number>(0);
  const [totalMessages, setTotalMessages] = useState<number>(0);
  const messageCountRef = useRef<number>(0);
  const lastSecondRef = useRef<number>(Date.now());

  // Batched update function for better performance
  const flushUpdates = useCallback(() => {
    if (updateTimeoutRef.current) {
      clearTimeout(updateTimeoutRef.current);
      updateTimeoutRef.current = null;
    }

    if (pendingTrainUpdates.current.size > 0) {
      setTrains(Array.from(trainsMapRef.current.values()));
      pendingTrainUpdates.current.clear();
    }

    if (pendingTravellerUpdates.current.size > 0) {
      setTravellers(Array.from(travellersMapRef.current.values()));
      pendingTravellerUpdates.current.clear();
    }
  }, []);

  // Throttled update scheduler - batches updates for better performance
  const scheduleUpdate = useCallback(() => {
    if (!updateTimeoutRef.current) {
      updateTimeoutRef.current = setTimeout(flushUpdates, 16); // ~60fps
    }
  }, [flushUpdates]);

  const connect = () => {
    try {
      setConnectionStatus('connecting');
      ws.current = new WebSocket(url);

      ws.current.onopen = () => {
        console.log('WebSocket connected to', url);
        setConnectionStatus('connected');

        // Clear any reconnection attempts
        if (reconnectTimeoutRef.current) {
          clearTimeout(reconnectTimeoutRef.current);
          reconnectTimeoutRef.current = null;
        }
      };

      ws.current.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data);

          // Track message rate
          const now = Date.now();
          messageCountRef.current += 1;
          setTotalMessages(prev => prev + 1);

          // Calculate messages per second every second
          if (now - lastSecondRef.current >= 1000) {
            setMessagesPerSecond(messageCountRef.current);
            messageCountRef.current = 0;
            lastSecondRef.current = now;
          }

          if (message.type === 'train_update' && message.data) {
            const trainData: Train = message.data;
            trainsMapRef.current.set(trainData.train_id, trainData);
            pendingTrainUpdates.current.add(trainData.train_id);
            scheduleUpdate();
          } else if (message.type === 'traveller_update' && message.data) {
            const travellerData: Traveller = message.data;
            travellersMapRef.current.set(travellerData.traveller_id, travellerData);
            pendingTravellerUpdates.current.add(travellerData.traveller_id);
            scheduleUpdate();
          } else if (message.type === 'ping') {
            // Respond to server ping with pong
            if (ws.current?.readyState === WebSocket.OPEN) {
              ws.current.send(JSON.stringify({ type: 'pong' }));
            }
          }
        } catch (error) {
          console.error('Error parsing WebSocket message:', error, event.data);
        }
      };

      ws.current.onclose = () => {
        console.log('WebSocket disconnected');
        setConnectionStatus('disconnected');

        // Attempt to reconnect after 3 seconds
        reconnectTimeoutRef.current = setTimeout(() => {
          console.log('Attempting to reconnect...');
          connect();
        }, 3000);
      };

      ws.current.onerror = (error) => {
        console.error('WebSocket error:', error);
        setConnectionStatus('disconnected');
      };

    } catch (error) {
      console.error('Failed to create WebSocket connection:', error);
      setConnectionStatus('disconnected');
    }
  };

  const fetchInitialTravellers = async () => {
    try {
      const response = await fetch('/api/travellers');
      if (response.ok) {
        const initialTravellers = await response.json();
        // Populate Map and trigger update
        initialTravellers.forEach((traveller: Traveller) => {
          travellersMapRef.current.set(traveller.traveller_id, traveller);
          pendingTravellerUpdates.current.add(traveller.traveller_id);
        });
        scheduleUpdate();
        console.log('Loaded initial travellers:', initialTravellers.length);
      }
    } catch (error) {
      console.error('Failed to fetch initial travellers:', error);
    }
  };

  useEffect(() => {
    connect();
    fetchInitialTravellers(); // Load initial traveller data

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (updateTimeoutRef.current) {
        clearTimeout(updateTimeoutRef.current);
      }
      if (ws.current) {
        ws.current.close();
      }
    };
  }, [url]); // eslint-disable-line react-hooks/exhaustive-deps

  // Clean up expired trains and travellers (haven't been updated in 30 seconds)
  // Also periodically refresh travellers if we have very few (backup mechanism)
  useEffect(() => {
    const interval = setInterval(() => {
      const now = Date.now() / 1000;
      let trainsChanged = false;
      let travellersChanged = false;

      // Clean expired trains
      trainsMapRef.current.forEach((train, trainId) => {
        if ((now - train.last_update) >= 30) {
          trainsMapRef.current.delete(trainId);
          pendingTrainUpdates.current.add(trainId);
          trainsChanged = true;
        }
      });

      // Clean expired travellers
      travellersMapRef.current.forEach((traveller, travellerId) => {
        if ((now - traveller.last_update) >= 30) {
          travellersMapRef.current.delete(travellerId);
          pendingTravellerUpdates.current.add(travellerId);
          travellersChanged = true;
        }
      });

      // If we have very few travellers and connection is good, refresh as backup
      if (travellersMapRef.current.size < 2 && connectionStatus === 'connected') {
        fetchInitialTravellers();
      }

      // Schedule update if anything changed
      if (trainsChanged || travellersChanged) {
        scheduleUpdate();
      }
    }, 15000); // Check every 15 seconds

    return () => clearInterval(interval);
  }, [connectionStatus, scheduleUpdate]);

  return {
    trains,
    travellers,
    connectionStatus,
    messagesPerSecond,
    totalMessages,
    reconnect: connect
  };
};