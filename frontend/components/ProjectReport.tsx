import React from 'react';

interface ProjectReportProps {
  onClose: () => void;
}

const ProjectReport: React.FC<ProjectReportProps> = ({ onClose }) => {
  return (
    <div className="fixed inset-0 bg-black bg-opacity-60 flex justify-center items-center z-50 p-4 animate-fade-in">
      <div className="bg-white rounded-lg shadow-2xl max-w-4xl w-full max-h-[90vh] overflow-y-auto p-8 lg:p-12 relative font-serif">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-gray-400 hover:text-gray-800 text-4xl font-light"
          aria-label="Close report"
        >
          &times;
        </button>

        <header className="text-center mb-10 border-b pb-6">
            <h3 className="text-sm font-sans tracking-widest text-gray-500 uppercase">Project Concept Sheet</h3>
            <h1 className="text-5xl font-bold text-gray-800 mt-2">GenRutas</h1>
            <p className="text-gray-600 mt-3 font-sans text-base">LOGISTICS | ELECTRIC MOBILITY | ARTIFICIAL INTELLIGENCE</p>
        </header>

        <section className="mb-8">
          <h2 className="text-3xl font-bold text-gray-800 border-l-4 border-primary pl-4 mb-4">OBJECTIVE.</h2>
          <p className="text-gray-700 leading-relaxed text-lg">
            Develop a cloud-based system that uses artificial intelligence to plan and optimize <strong>electric feeder transport routes</strong>, applicable to universities, workplaces and other communities. The system seeks to minimize total distance and energy use, taking into account variable passenger demand, vehicle battery range and the location of charging stations, to promote more sustainable and efficient mobility.
          </p>
        </section>

        <section className="mb-8">
            <h2 className="text-3xl font-bold text-gray-800 border-l-4 border-primary pl-4 mb-4">SCOPE.</h2>
            <ul className="list-disc list-inside text-gray-700 space-y-3 leading-relaxed text-lg">
                <li>Reduce operating costs by minimizing distance and energy consumption.</li>
                <li>Optimize the use of the electric fleet, balancing route assignment to maximize coverage and meet demand.</li>
                <li>Minimize the carbon footprint of transport operations by favoring electric mobility and cutting unnecessary kilometers.</li>
                <li>Integrate battery range and charging stops into route planning to ensure operational feasibility.</li>
                <li>Give planners a set of optimal solutions (Pareto front) that balance conflicting objectives (e.g., time vs. energy use).</li>
            </ul>
        </section>
        
        <section className="mb-8">
            <h2 className="text-3xl font-bold text-gray-800 border-l-4 border-primary pl-4 mb-4">TARGET AUDIENCE.</h2>
            <p className="text-gray-700 leading-relaxed text-lg">
                The project is aimed at decision-makers: university campus administrators, fleet operators, urban planners and local governments that want to implement or improve feeder (first/last-mile) transport with electric vehicles.
            </p>
        </section>
        
        <section className="mb-8">
            <h2 className="text-3xl font-bold text-gray-800 border-l-4 border-primary pl-4 mb-4">TECHNOLOGY PROCESS.</h2>
            <ol className="list-decimal list-inside text-gray-700 space-y-8 leading-relaxed text-lg">
                <li>
                    <strong>Interactive Scenario Definition:</strong> The user sets up the problem by placing the base, passenger pickup points and charging stations on the map. The control panel lets them adjust key parameters such as vehicle capacity, passenger demand and electric fleet specifications.
                    <img src="https://i.ibb.co/hR7qG1p/Captura-de-pantalla-2024-07-25-a-la-s-12-14-36.png" alt="Setup Panel and Map" className="w-full rounded-lg shadow-md my-4 border" />
                    <p className="mt-4 text-base font-sans">The input parameters collected by the frontend are:</p>
                    <ul className="list-disc list-inside text-gray-700 space-y-2 mt-2 font-sans text-base">
                      <li><strong>Points (Locations):</strong> A list of objects with ID, latitude, longitude, type ('base', 'pickup point', 'charging station') and passenger demand.</li>
                      <li><strong>Number of Buses:</strong> The number of electric vehicles available.</li>
                      <li><strong>Vehicle Capacity (passengers):</strong> The maximum number of passengers each bus can carry.</li>
                      <li><strong>Operating Window and Start Time:</strong> The time range in which routes must be completed.</li>
                      <li><strong>Vehicle Battery and Consumption:</strong> Battery capacity (kWh) and energy efficiency (kWh/km).</li>
                    </ul>
                </li>
                
                <li>
                    <strong>Optimization with Genetic Algorithms (NSGA-II):</strong> When optimization is requested, the frontend sends the data to the backend, which uses the NSGA-II algorithm to explore thousands of route combinations, evaluating each against multiple objectives: minimizing distance, time and energy use.
                </li>
                 
                <li>
                    <strong>Results Visualization and Analysis:</strong> The frontend receives and displays the "Pareto front" with the best solutions found.
                    <img src="https://i.ibb.co/XzYJ9bT/Captura-de-pantalla-2024-07-25-a-la-s-12-15-23.png" alt="Results map with routes" className="w-full rounded-lg shadow-md my-4 border" />
                    <p className="mt-4 text-base font-sans">The results panel shows:</p>
                    <ul className="list-disc list-inside text-gray-700 space-y-2 mt-2 font-sans text-base">
                      <li><strong>Pareto Chart:</strong> An interactive chart showing the trade-off between time and distance.</li>
                      <li><strong>Routes on the Map:</strong> When a solution is selected, its routes are drawn on the map, color-coded.</li>
                      <li><strong>Detailed Itinerary and Energy Metrics:</strong> Each route can be expanded to see its itinerary, along with energy use, cost and CO₂ saved.</li>
                    </ul>
                    <img src="https://i.ibb.co/PM9b7gR/Captura-de-pantalla-2024-07-25-a-la-s-12-15-41.png" alt="Results panel with chart and itinerary" className="w-full rounded-lg shadow-md my-4 border" />
                </li>
            </ol>
        </section>
        
        <section>
            <h2 className="text-3xl font-bold text-gray-800 border-l-4 border-primary pl-4 mb-4">PROJECT RELEVANCE.</h2>
            <p className="text-gray-700 leading-relaxed text-lg">
                GenRutas addresses the question: <strong>How can we design feeder transport systems that are efficient, affordable and sustainable?</strong> By applying AI to this challenge, the project offers a practical tool to reduce operating costs and carbon footprint, helping organizations adopt electric mobility in a smart, data-driven way.
            </p>
        </section>

      </div>
       <style>{`
        .animate-fade-in {
            animation: fadeIn 0.3s ease-in-out;
        }
        @keyframes fadeIn {
            from { opacity: 0; }
            to { opacity: 1; }
        }
      `}</style>
    </div>
  );
};

export default ProjectReport;