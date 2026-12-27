import React from 'react';
import { Node } from '../types';
import { TrashIcon } from './icons';
import NumberInput from './NumberInput';
import { NodeTypeToAdd } from '../App';

interface ControlPanelProps {
  nodes: Node[];
  onOptimize: () => void;
  onUpdateDemand: (id: number, demand: number) => void;
  onDeleteNode: (id: number) => void;
  onSaveScenario: () => void;
  onLoadScenarioClick: () => void;
  vehicleCapacity: number;
  setVehicleCapacity: (value: number) => void;
  numberOfVehicles: number;
  setNumberOfVehicles: (value: number) => void;
  timeWindow: [string, string];
  setTimeWindow: (value: [string, string]) => void;
  startTime: string;
  setStartTime: (value: string) => void;
  serviceTime: number;
  setServiceTime: (value: number) => void;
  vehicleAutonomy: number;
  setVehicleAutonomy: (value: number) => void;
  vehicleConsumption: number;
  setVehicleConsumption: (value: number) => void;
  nodeTypeToAdd: NodeTypeToAdd;
  setNodeTypeToAdd: (type: NodeTypeToAdd) => void;
}

const ControlPanel: React.FC<ControlPanelProps> = ({ 
  nodes, onOptimize, onUpdateDemand, onDeleteNode, onSaveScenario, onLoadScenarioClick,
  vehicleCapacity, setVehicleCapacity, numberOfVehicles, setNumberOfVehicles, 
  timeWindow, setTimeWindow, startTime, setStartTime, serviceTime, setServiceTime,
  vehicleAutonomy, setVehicleAutonomy, vehicleConsumption, setVehicleConsumption,
  nodeTypeToAdd, setNodeTypeToAdd
}) => {
  
  const handleTimeChange = (index: 0 | 1, value: string) => {
    const newTimeWindow = [...timeWindow] as [string, string];
    newTimeWindow[index] = value;
    setTimeWindow(newTimeWindow);
  };

  const timeOptions = Array.from({ length: 48 }, (_, i) => {
    const hour = Math.floor(i / 2);
    const minute = i % 2 === 0 ? '00' : '30';
    return `${String(hour).padStart(2, '0')}:${minute}`;
  });

  const hasDepot = nodes.some(n => n.type === 'depot');

  const getGuidanceMessage = () => {
    if (!hasDepot) {
      return "Welcome! Start by clicking on the map to place the vehicle Base (depot).";
    }
    if (nodes.length === 1) {
      return "Great! Now add passenger pickup points or charging stations on the map.";
    }
    return "You can adjust the demand (people) at each point. When you are ready, click 'Optimize Routes'.";
  };


  return (
    <div className="flex flex-col h-full">
      <h2 className="text-xl font-bold text-text-main mb-4 border-b pb-2">Optimization Settings</h2>
      
      <div className="mb-6 space-y-4">
        <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="vehicles" className="block text-sm font-medium text-text-light mb-1">
                Number of buses
              </label>
              <NumberInput
                id="vehicles"
                min={1}
                integer
                value={numberOfVehicles}
                onValueChange={setNumberOfVehicles}
                className="mt-1 block w-full px-3 py-2 bg-white border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-primary focus:border-primary sm:text-sm"
              />
            </div>
            <div>
              <label htmlFor="capacity" className="block text-sm font-medium text-text-light mb-1">
                Capacity (passengers)
              </label>
              <NumberInput
                id="capacity"
                min={1}
                integer
                value={vehicleCapacity}
                onValueChange={setVehicleCapacity}
                className="mt-1 block w-full px-3 py-2 bg-white border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-primary focus:border-primary sm:text-sm"
              />
            </div>
        </div>
        <div>
           <label className="block text-sm font-medium text-text-light mb-1">
            Operating window
          </label>
          <div className="flex items-center space-x-2">
            <select value={timeWindow[0]} onChange={e => handleTimeChange(0, e.target.value)} className="mt-1 block w-full px-3 py-2 bg-white border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-primary focus:border-primary sm:text-sm appearance-none">
              {timeOptions.map(time => <option key={`start-${time}`} value={time}>{time}</option>)}
            </select>
            <span className="text-gray-500">-</span>
            <select value={timeWindow[1]} onChange={e => handleTimeChange(1, e.target.value)} className="mt-1 block w-full px-3 py-2 bg-white border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-primary focus:border-primary sm:text-sm appearance-none">
              {timeOptions.map(time => <option key={`end-${time}`} value={time}>{time}</option>)}
            </select>
          </div>
        </div>
         <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label htmlFor="startTime" className="block text-sm font-medium text-text-light mb-1">
                Start time
              </label>
              <select id="startTime" value={startTime} onChange={e => setStartTime(e.target.value)} className="mt-1 block w-full px-3 py-2 bg-white border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-primary focus:border-primary sm:text-sm appearance-none">
                {timeOptions.map(time => <option key={`start-time-${time}`} value={time}>{time}</option>)}
              </select>
            </div>
             <div>
              <label htmlFor="serviceTime" className="block text-sm font-medium text-text-light mb-1">
                Stop time (min)
              </label>
              <NumberInput
                id="serviceTime"
                min={0}
                integer
                value={serviceTime}
                onValueChange={setServiceTime}
                className="mt-1 block w-full px-3 py-2 bg-white border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-primary focus:border-primary sm:text-sm"
              />
            </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 p-3 bg-gray-50 rounded-md border">
            <div>
                <label htmlFor="vehicleAutonomy" className="block text-sm font-medium text-text-light mb-1">
                    Battery (kWh)
                </label>
                <NumberInput
                    id="vehicleAutonomy" min={1} step="1" value={vehicleAutonomy}
                    onValueChange={setVehicleAutonomy}
                    className="mt-1 block w-full px-3 py-2 bg-white border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-primary focus:border-primary sm:text-sm"
                />
            </div>
            <div>
                <label htmlFor="vehicleConsumption" className="block text-sm font-medium text-text-light mb-1">
                    Consumption (kWh/km)
                </label>
                <NumberInput
                    id="vehicleConsumption" min={0.1} step="0.1" value={vehicleConsumption}
                    onValueChange={setVehicleConsumption}
                    className="mt-1 block w-full px-3 py-2 bg-white border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-primary focus:border-primary sm:text-sm"
                />
            </div>
        </div>
      </div>

      <div className="flex-grow overflow-y-auto mb-4">
        <h3 className="text-lg font-semibold text-text-main mb-2">Locations</h3>
        <p className="text-sm text-text-light mb-4 bg-green-50 p-3 rounded-md border border-green-200">
            {getGuidanceMessage()}
        </p>

        <div className="mb-4">
            <label className="block text-sm font-medium text-text-light mb-2">Type of point to add:</label>
            <div className="flex rounded-md shadow-sm">
                <button
                    type="button"
                    onClick={() => setNodeTypeToAdd('container')}
                    className={`relative inline-flex items-center px-4 py-2 rounded-l-md border text-sm font-medium focus:z-10 focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary ${nodeTypeToAdd === 'container' ? 'bg-primary text-white border-primary' : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50'}`}
                >
                    Pickup point
                </button>
                <button
                    type="button"
                    onClick={() => setNodeTypeToAdd('charging_station')}
                    className={`-ml-px relative inline-flex items-center px-4 py-2 rounded-r-md border text-sm font-medium focus:z-10 focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary ${nodeTypeToAdd === 'charging_station' ? 'bg-primary text-white border-primary' : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50'}`}
                >
                    Charging station
                </button>
            </div>
        </div>


        <div className="space-y-3 pr-2">
          {nodes.map((node) => (
            <div key={node.id} className="flex items-center justify-between p-2 rounded-md bg-gray-50 border">
              <span className={`font-semibold ${node.type === 'depot' ? 'text-primary' : (node.type === 'charging_station' ? 'text-accent' : 'text-secondary')}`}>
                {node.type === 'depot' ? `Base ${node.id}` : (node.type === 'container' ? `Point ${node.id}`: `Charger ${node.id}`)}
              </span>
              <div className="flex items-center">
                {node.type === 'container' && (
                   <>
                      <label htmlFor={`demand-${node.id}`} className="text-sm mr-2">Demand (people):</label>
                      <NumberInput
                          id={`demand-${node.id}`}
                          min={0}
                          integer
                          value={node.demand}
                          onValueChange={(v) => onUpdateDemand(node.id, v)}
                          className="w-20 px-2 py-1 bg-white border border-gray-300 rounded-md shadow-sm sm:text-sm focus:outline-none focus:ring-primary focus:border-primary"
                      />
                   </>
                )}
                 {node.type !== 'depot' && (
                     <button 
                        onClick={() => onDeleteNode(node.id)} 
                        className="ml-3 text-red-500 hover:text-red-700 transition-colors"
                        aria-label={`Delete point ${node.id}`}
                      >
                        <TrashIcon className="h-5 w-5" />
                      </button>
                 )}
              </div>
            </div>
          ))}
          {nodes.length === 0 && <p className="text-center text-gray-400">Waiting for the Base location...</p>}
        </div>
      </div>
      
      <div className="mt-auto pt-4 border-t">
        <div className="flex space-x-2 mb-2">
            <button
                onClick={onSaveScenario}
                disabled={nodes.length === 0}
                className="w-full py-2 px-4 border border-secondary text-secondary rounded-md shadow-sm text-sm font-medium hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-secondary disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
                Save Scenario
            </button>
            <button
                onClick={onLoadScenarioClick}
                className="w-full py-2 px-4 border border-secondary text-secondary rounded-md shadow-sm text-sm font-medium hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-secondary disabled:opacity-50 transition-colors"
            >
                Load Scenario
            </button>
        </div>
        <button
          onClick={onOptimize}
          disabled={nodes.length < 2}
          className="w-full py-3 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-primary hover:bg-green-600 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors"
        >
          Optimize Routes
        </button>
      </div>
    </div>
  );
};

export default ControlPanel;