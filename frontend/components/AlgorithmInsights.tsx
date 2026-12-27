import React from 'react';
import { Graficas } from '../types';

interface AlgorithmInsightsProps {
  graficas: Graficas;
}

const AlgorithmInsights: React.FC<AlgorithmInsightsProps> = ({ graficas }) => {
  const hasValidGraphs = graficas && graficas.progreso_optimizacion && graficas.soluciones_finales;

  return (
    <div className="space-y-6 p-4 bg-gray-50 rounded-lg border animate-fade-in">
      <h3 className="text-lg font-semibold text-text-main border-b pb-2">How the Algorithm Works</h3>
      
      {!hasValidGraphs ? (
        <div className="p-4 bg-yellow-100 text-yellow-800 rounded-md border border-yellow-300">
          <p><span className="font-bold">Display error:</span> The algorithm charts are not available in the API response. Please check the backend service.</p>
        </div>
      ) : (
        <>
          <div className="insight-item">
            <h4 className="font-semibold mb-2 text-text-light">Optimization Progress</h4>
            <p className="text-xs text-gray-500 mb-2">
              This chart shows how the algorithm improved its solutions over 100 generations. The 'Best' solution (blue line) improves steadily, showing convergence.
            </p>
            <img src={graficas.progreso_optimizacion} alt="Optimization progress chart" className="w-full rounded-md border shadow-sm" />
          </div>

          <div className="insight-item">
            <h4 className="font-semibold mb-2 text-text-light">Final Solution Space</h4>
            <p className="text-xs text-gray-500 mb-2">
              This shows all final solutions considered. The Pareto front is highlighted; its first solution is selected automatically in the interactive chart above.
            </p>
            <img src={graficas.soluciones_finales} alt="Final solution space chart" className="w-full rounded-md border shadow-sm" />
          </div>
        </>
      )}

      <style>{`
        .animate-fade-in {
            animation: fadeIn 0.5s ease-in-out;
        }
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(-10px); }
            to { opacity: 1; transform: translateY(0); }
        }
      `}</style>
    </div>
  );
};

export default AlgorithmInsights;