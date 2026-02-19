import { useEffect, useRef, memo } from 'react';
import L from 'leaflet';
import { CellTower, TowerStatus } from '@/types';
import { getMarkerColor } from '@/utils/helpers';
import { TowerStatusFilter } from './MapStats';

interface GlobalMapProps {
  towers: CellTower[];
  onTowerClick: (tower: CellTower) => void;
  statusFilter?: TowerStatusFilter;
}

const GlobalMap = memo(({ towers, onTowerClick, statusFilter = 'all' }: GlobalMapProps) => {
  const mapRef = useRef<L.Map | null>(null);
  const markersRef = useRef<Map<string, L.CircleMarker>>(new Map());
  // Track previous tower status to only update changed markers
  const prevTowerStatusRef = useRef<Map<string, string>>(new Map());
  const prevStatusFilterRef = useRef<TowerStatusFilter>('all');
  // Track hidden markers for cleanup
  const hiddenMarkersTimeRef = useRef<Map<string, number>>(new Map());

  useEffect(() => {
    // Initialize map only once
    if (!mapRef.current) {
      const mapContainer = document.getElementById('map');
      if (!mapContainer) {
        console.error('Map container not found!');
        return;
      }

      // Clear any existing Leaflet instances
      mapContainer.innerHTML = '';
      mapContainer.className = 'w-full h-full';

      const map = L.map('map', {
        center: [20, 0],
        zoom: 2,
        minZoom: 2,
        maxZoom: 18, // Allow zooming in to street level for verification
        maxBounds: [
          [-90, -180],
          [90, 180],
        ],
        maxBoundsViscosity: 1.0,
        preferCanvas: false, // Ensure we use SVG renderer
        zoomControl: false, // Disable default zoom control (top-left)
      });

      // Add zoom control to bottom-left
      L.control.zoom({
        position: 'bottomleft'
      }).addTo(map);

      // Add dark theme tile layer
      L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution:
          '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: 'abcd',
        maxZoom: 20,
      }).addTo(map);

      mapRef.current = map;
    }

    return () => {
      // Cleanup on unmount
      if (mapRef.current) {
        markersRef.current.clear();
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);

  // Keep a ref to the current towers so click handlers always have the latest data
  const towersRef = useRef<Map<string, CellTower>>(new Map());

  // Update towers ref whenever towers change
  useEffect(() => {
    towersRef.current = new Map(towers.map((t) => [t.tower_id, t]));
  }, [towers]);

  useEffect(() => {
    if (!mapRef.current || towers.length === 0) {
      return;
    }

    const map = mapRef.current;
    const overlayPane = map.getPane('overlayPane');

    // Only create markers once
    if (markersRef.current.size === 0 && overlayPane) {
      // Add all tower markers
      towers.forEach((tower) => {
        const color = getMarkerColor(tower.status);

        const marker = L.circleMarker([tower.latitude, tower.longitude], {
          radius: 4,
          fillColor: color,
          color: color,
          weight: 1,
          opacity: 1,
          fillOpacity: 0.8,
        });

        // Add tooltip (shows on hover)
        marker.bindTooltip(
          `<div class="text-sm">
            <strong>${tower.tower_id}</strong><br/>
            Status: ${tower.status}<br/>
            City: ${tower.city}
          </div>`,
          {
            direction: 'top',
            offset: [0, -5],
          }
        );

        // Handle click - use towersRef to always get the latest tower data
        const towerId = tower.tower_id;
        marker.on('click', () => {
          const currentTower = towersRef.current.get(towerId);
          console.log(`[GlobalMap] Marker clicked: ${towerId}, found tower: ${!!currentTower}`);
          if (currentTower) {
            onTowerClick(currentTower);
          } else {
            console.warn(`[GlobalMap] Tower not found in towersRef: ${towerId}`);
          }
        });

        marker.addTo(map);
        markersRef.current.set(tower.tower_id, marker);
      });

      // Force map to invalidate size and redraw
      map.invalidateSize();
  } else {
    // Efficiently update marker colors and visibility using Map lookup (O(1) instead of O(n))
    const towerMap = new Map(towers.map((t) => [t.tower_id, t]));
    const statusFilterChanged = statusFilter !== prevStatusFilterRef.current;
    const now = Date.now();

    markersRef.current.forEach((marker, towerId) => {
      const tower = towerMap.get(towerId);

      if (!tower) {
        // Tower is filtered out - hide the marker and track for cleanup
        const hiddenSince = hiddenMarkersTimeRef.current.get(towerId) || now;
        hiddenMarkersTimeRef.current.set(towerId, hiddenSince);

        // Remove marker if hidden for more than 60 seconds (memory cleanup)
        if (now - hiddenSince > 60000) {
          marker.remove();
          markersRef.current.delete(towerId);
          hiddenMarkersTimeRef.current.delete(towerId);
          prevTowerStatusRef.current.delete(towerId);
          return;
        }

        marker.setStyle({
          opacity: 0,
          fillOpacity: 0
        });
        return;
      }

      // Clear from hidden tracking if visible - but remember if it was hidden
      const wasHidden = hiddenMarkersTimeRef.current.has(towerId);
      hiddenMarkersTimeRef.current.delete(towerId);

      const prevStatus = prevTowerStatusRef.current.get(towerId);

      // Only update if status changed, filter changed, or marker was previously hidden
      if (tower.status === prevStatus && !statusFilterChanged && !wasHidden) {
        return; // Skip update - no change
      }

      const color = getMarkerColor(tower.status);

      // Check if tower should be visible based on status filter
      const isIssue = tower.status === TowerStatus.DEGRADED || tower.status === TowerStatus.OUTAGE;
      const shouldShow = statusFilter === 'all' ||
                        (statusFilter === 'issues' && isIssue) ||
                        (statusFilter === 'healthy' && tower.status === TowerStatus.HEALTHY);

      // Update both fill and stroke colors for visibility
      marker.setStyle({
        fillColor: color,
        color: color,
        opacity: shouldShow ? 1 : 0.1,
        fillOpacity: shouldShow ? 0.8 : 0.05
      });

      // Update tooltip with current status
      marker.setTooltipContent(
        `<div class="text-sm">
          <strong>${tower.tower_id}</strong><br/>
          Status: <span style="color: ${color}; font-weight: bold;">${tower.status.toUpperCase()}</span><br/>
          City: ${tower.city}
        </div>`
      );

      // Track new status
      prevTowerStatusRef.current.set(towerId, tower.status);
    });

    // Update previous filter ref
    prevStatusFilterRef.current = statusFilter;
  }
}, [towers, onTowerClick, statusFilter]);

  return <div id="map" className="w-full h-full" />;
});

GlobalMap.displayName = 'GlobalMap';

export default GlobalMap;
