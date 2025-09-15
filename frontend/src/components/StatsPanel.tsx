import React from 'react';

interface Train {
  train_id: string;
  at_station: boolean;
  speed_kmh: number;
}

interface Traveller {
  traveller_id: string;
  state: string;
}

interface StatsData {
  routes: number;
  trains: Train[];
  travellers: Traveller[];
  connectionStatus: 'connecting' | 'connected' | 'disconnected';
  messagesPerSecond: number;
  totalMessages: number;
}

interface StatsPanelProps {
  stats: StatsData;
}

const StatsPanel: React.FC<StatsPanelProps> = ({ stats }) => {
  const getTrainStats = () => {
    const atStation = stats.trains.filter(t => t.at_station).length;
    const traveling = stats.trains.length - atStation;
    const avgSpeed = stats.trains.length > 0
      ? stats.trains.reduce((sum, t) => sum + t.speed_kmh, 0) / stats.trains.length
      : 0;

    return { atStation, traveling, avgSpeed };
  };

  const getTravellerStats = () => {
    const states = stats.travellers.reduce((acc, t) => {
      acc[t.state] = (acc[t.state] || 0) + 1;
      return acc;
    }, {} as Record<string, number>);

    return {
      spawning: states.spawning || 0,
      walkingToStation: states.walking_to_station || 0,
      waiting: states.waiting_at_station || 0,
      onTrain: states.on_train || 0,
      walkingToDestination: states.walking_to_final_destination || 0,
      completed: states.completed || 0
    };
  };

  const trainStats = getTrainStats();
  const travellerStats = getTravellerStats();

  const getConnectionColor = () => {
    switch (stats.connectionStatus) {
      case 'connected': return '#2ed573';
      case 'connecting': return '#ffa500';
      case 'disconnected': return '#ff4757';
      default: return '#7f8c8d';
    }
  };

  return (
    <div style={{
      position: 'fixed',
      bottom: '20px',
      right: '20px',
      width: '280px',
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      border: '1px solid #ddd',
      borderRadius: '8px',
      boxShadow: '0 4px 12px rgba(0,0,0,0.15)',
      zIndex: 1000,
      fontFamily: 'system-ui, -apple-system, sans-serif',
      fontSize: '12px'
    }}>
      {/* Header */}
      <div style={{
        padding: '12px 16px',
        borderBottom: '1px solid #eee',
        backgroundColor: '#f8f9fa',
        borderRadius: '8px 8px 0 0'
      }}>
        <h3 style={{ margin: 0, fontSize: '14px', fontWeight: '600', color: '#495057' }}>
          📊 Live Statistics
        </h3>
      </div>

      {/* Content */}
      <div style={{ padding: '12px 16px' }}>
        {/* Connection Status */}
        <div style={{ marginBottom: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', marginBottom: '4px' }}>
            <div style={{
              width: '8px',
              height: '8px',
              borderRadius: '50%',
              backgroundColor: getConnectionColor(),
              marginRight: '6px'
            }} />
            <span style={{ fontWeight: '500', color: '#495057' }}>
              {stats.connectionStatus.charAt(0).toUpperCase() + stats.connectionStatus.slice(1)}
            </span>
          </div>
          <div style={{ fontSize: '11px', color: '#6c757d' }}>
            {stats.messagesPerSecond.toFixed(1)} msg/s • {stats.totalMessages} total
          </div>
        </div>

        {/* Routes */}
        <div style={{ marginBottom: '12px' }}>
          <div style={{ fontWeight: '500', color: '#495057', marginBottom: '2px' }}>
            🛤️ Routes
          </div>
          <div style={{ color: '#6c757d' }}>
            {stats.routes} active routes
          </div>
        </div>

        {/* Trains */}
        <div style={{ marginBottom: '12px' }}>
          <div style={{ fontWeight: '500', color: '#495057', marginBottom: '2px' }}>
            🚂 Trains ({stats.trains.length})
          </div>
          <div style={{ color: '#6c757d', lineHeight: '1.3' }}>
            {trainStats.atStation} at station • {trainStats.traveling} traveling
            {stats.trains.length > 0 && (
              <div>Avg speed: {trainStats.avgSpeed.toFixed(0)} km/h</div>
            )}
          </div>
        </div>

        {/* Travellers */}
        <div>
          <div style={{ fontWeight: '500', color: '#495057', marginBottom: '2px' }}>
            🚶 Travellers ({stats.travellers.length})
          </div>
          <div style={{ color: '#6c757d', lineHeight: '1.3' }}>
            {travellerStats.spawning > 0 && <div>🟠 {travellerStats.spawning} spawning</div>}
            {travellerStats.walkingToStation > 0 && <div>🔵 {travellerStats.walkingToStation} walking to station</div>}
            {travellerStats.waiting > 0 && <div>🔴 {travellerStats.waiting} waiting</div>}
            {travellerStats.onTrain > 0 && <div>🟢 {travellerStats.onTrain} on train</div>}
            {travellerStats.walkingToDestination > 0 && <div>🟣 {travellerStats.walkingToDestination} walking to destination</div>}
            {travellerStats.completed > 0 && <div>⚫ {travellerStats.completed} completed</div>}
            {stats.travellers.length === 0 && <div>No active travellers</div>}
          </div>
        </div>
      </div>
    </div>
  );
};

export default StatsPanel;