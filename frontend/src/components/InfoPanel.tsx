import React from 'react';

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

interface Station {
  id: string;
  name: string;
  city: string;
  state: string;
  lat: number;
  lon: number;
  waitingTravellers?: number;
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
  data: Train | Station | Traveller;
}

interface InfoPanelProps {
  selectedEntity: SelectedEntity | null;
  onClose: () => void;
  travellers: Traveller[];
}

const InfoPanel: React.FC<InfoPanelProps> = ({ selectedEntity, onClose, travellers }) => {
  if (!selectedEntity) {
    return null;
  }

  const formatLastUpdate = (timestamp: number) => {
    const secondsAgo = Math.floor((Date.now() / 1000) - timestamp);
    return `${secondsAgo}s ago`;
  };

  const getDestinationInfo = (train: Train) => {
    // For now, we'll show basic route info
    // In the future, this could query the route segments to show next station
    return {
      nextStation: train.current_station || 'Unknown',
      routeName: train.route_id.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())
    };
  };

  return (
    <div style={{
      position: 'fixed',
      top: '20px',
      right: '20px',
      width: '320px',
      backgroundColor: 'white',
      border: '1px solid #ccc',
      borderRadius: '8px',
      boxShadow: '0 4px 12px rgba(0,0,0,0.15)',
      zIndex: 1000,
      fontFamily: 'system-ui, -apple-system, sans-serif'
    }}>
      <div style={{
        padding: '16px',
        borderBottom: '1px solid #eee',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        backgroundColor: '#f8f9fa',
        borderRadius: '8px 8px 0 0'
      }}>
        <h3 style={{ margin: 0, fontSize: '18px', fontWeight: '600' }}>
          {selectedEntity.type === 'train' ? '🚂 Train Details' :
           selectedEntity.type === 'traveller' ? '🚶 Traveller Details' : '🏪 Station Details'}
        </h3>
        <button
          onClick={onClose}
          style={{
            border: 'none',
            background: 'none',
            fontSize: '20px',
            cursor: 'pointer',
            padding: '4px',
            borderRadius: '4px'
          }}
          onMouseOver={(e) => e.currentTarget.style.backgroundColor = '#e9ecef'}
          onMouseOut={(e) => e.currentTarget.style.backgroundColor = 'transparent'}
        >
          ×
        </button>
      </div>

      <div style={{ padding: '16px' }}>
        {selectedEntity.type === 'train' ? (
          <TrainInfo train={selectedEntity.data as Train} travellers={travellers} />
        ) : selectedEntity.type === 'traveller' ? (
          <TravellerInfo traveller={selectedEntity.data as Traveller} />
        ) : (
          <StationInfo station={selectedEntity.data as Station} />
        )}
      </div>
    </div>
  );
};

const TrainInfo: React.FC<{ train: Train; travellers: Traveller[] }> = ({ train, travellers }) => {
  const getDestinationInfo = (train: Train) => {
    return {
      nextStation: train.current_station || 'En route',
      routeName: train.route_id.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())
    };
  };

  const formatLastUpdate = (timestamp: number) => {
    const secondsAgo = Math.floor((Date.now() / 1000) - timestamp);
    return `${secondsAgo}s ago`;
  };

  const { nextStation, routeName } = getDestinationInfo(train);

  // Calculate travelers on this train
  const travellerOnTrain = travellers.filter(
    t => t.state === 'on_train' && t.current_train === train.train_id
  );

  return (
    <div>
      <div style={{ marginBottom: '16px' }}>
        <h4 style={{ margin: '0 0 8px 0', fontSize: '16px', color: '#495057' }}>
          {train.train_id}
        </h4>
        <div style={{
          display: 'inline-block',
          padding: '4px 8px',
          borderRadius: '12px',
          fontSize: '12px',
          fontWeight: '500',
          backgroundColor: train.at_station ? '#ff4757' : '#2ed573',
          color: 'white'
        }}>
          {train.at_station ? 'At Station' : 'Traveling'}
        </div>
      </div>

      <div style={{ display: 'grid', gap: '12px' }}>
        <InfoRow label="Route" value={routeName} />
        <InfoRow label="Speed" value={`${train.speed_kmh} km/h`} />

        {train.at_station ? (
          <InfoRow label="Current Station" value={train.current_station} />
        ) : (
          <InfoRow label="Progress" value={`${(train.segment_progress * 100).toFixed(1)}% of segment`} />
        )}

        <InfoRow label="Coordinates" value={`${train.lat.toFixed(4)}, ${train.lon.toFixed(4)}`} />
        <InfoRow label="Travelers" value={`${travellerOnTrain.length}`} />
        <InfoRow label="Last Update" value={formatLastUpdate(train.last_update)} />
      </div>
    </div>
  );
};

const TravellerInfo: React.FC<{ traveller: Traveller }> = ({ traveller }) => {
  const formatLastUpdate = (timestamp: number) => {
    const secondsAgo = Math.floor((Date.now() / 1000) - timestamp);
    return `${secondsAgo}s ago`;
  };

  const getStateDisplay = (state: string) => {
    switch (state) {
      case 'spawning': return 'Spawning';
      case 'walking_to_station': return 'Walking to Station';
      case 'waiting_at_station': return 'Waiting at Station';
      case 'on_train': return 'On Train';
      case 'walking_to_final_destination': return 'Walking to Final Destination';
      case 'completed': return 'Journey Complete';
      default: return state;
    }
  };

  const getStateColor = (state: string) => {
    switch (state) {
      case 'spawning': return '#ffa500';
      case 'walking_to_station': return '#0099ff';
      case 'waiting_at_station': return '#ff6b6b';
      case 'on_train': return '#2ed573';
      case 'walking_to_final_destination': return '#9b59b6';
      case 'completed': return '#7f8c8d';
      default: return '#3498db';
    }
  };

  return (
    <div>
      <div style={{ marginBottom: '16px' }}>
        <h4 style={{ margin: '0 0 4px 0', fontSize: '16px', color: '#495057' }}>
          {traveller.name}
        </h4>
        <p style={{ margin: '0', color: '#6c757d', fontSize: '12px' }}>
          ID: {traveller.traveller_id}
        </p>
        <div style={{
          display: 'inline-block',
          padding: '4px 8px',
          borderRadius: '12px',
          fontSize: '12px',
          fontWeight: '500',
          backgroundColor: getStateColor(traveller.state),
          color: 'white'
        }}>
          {getStateDisplay(traveller.state)}
        </div>
      </div>

      <div style={{ display: 'grid', gap: '12px' }}>
        <InfoRow label="Origin" value={traveller.origin_station || 'Unknown'} />
        <InfoRow label="Destination" value={traveller.destination_station || 'Unknown'} />
        {traveller.current_station && (
          <InfoRow label="Current Station" value={traveller.current_station} />
        )}
        {traveller.current_train && (
          <InfoRow label="Current Train" value={traveller.current_train} />
        )}
        <InfoRow label="Coordinates" value={`${traveller.lat.toFixed(4)}, ${traveller.lon.toFixed(4)}`} />
        <InfoRow label="Last Update" value={formatLastUpdate(traveller.last_update)} />
      </div>
    </div>
  );
};

const StationInfo: React.FC<{ station: Station }> = ({ station }) => {
  return (
    <div>
      <div style={{ marginBottom: '16px' }}>
        <h4 style={{ margin: '0 0 4px 0', fontSize: '16px', color: '#495057' }}>
          {station.name}
        </h4>
        <p style={{ margin: '0', color: '#6c757d', fontSize: '14px' }}>
          {station.city}, {station.state}
        </p>
      </div>

      <div style={{ display: 'grid', gap: '12px' }}>
        <InfoRow label="Station ID" value={station.id} />
        <InfoRow label="Coordinates" value={`${station.lat.toFixed(4)}, ${station.lon.toFixed(4)}`} />
        <InfoRow label="Waiting Travelers" value={`${station.waitingTravellers || 0}`} />
        <InfoRow label="Trains Today" value="1" />
        <InfoRow label="Status" value="Operational" />
      </div>
    </div>
  );
};

const InfoRow: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
    <span style={{ fontSize: '14px', color: '#6c757d', fontWeight: '500' }}>{label}:</span>
    <span style={{ fontSize: '14px', color: '#495057', fontWeight: '600' }}>{value}</span>
  </div>
);

export default InfoPanel;