import React, { useState } from 'react';
import { EscenarioImpacto, Impacto, Parametro } from '../types';
import { InformationCircleIcon } from './icons';

interface EnvironmentalImpactProps {
  impacto?: Impacto;
  parametros?: Parametro[];
}

const mxn = (x: number) => `$${x.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const num = (x: number, d = 2) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });

const COLOR_NIVEL: Record<Parametro['nivel'], string> = {
  oficial: 'bg-green-100 text-green-800',
  academico: 'bg-blue-100 text-blue-800',
  proxy: 'bg-yellow-100 text-yellow-800',
};

const ModalFuentes: React.FC<{ parametros: Parametro[]; onClose: () => void }> = ({ parametros, onClose }) => (
  <div className="fixed inset-0 bg-black bg-opacity-50 flex justify-center items-center z-50 p-4" onClick={onClose}>
    <div className="bg-white rounded-lg shadow-xl max-w-3xl w-full max-h-[85vh] overflow-y-auto p-6 relative" onClick={e => e.stopPropagation()}>
      <button onClick={onClose} className="absolute top-2 right-4 text-gray-400 hover:text-gray-600 text-3xl">&times;</button>
      <h3 className="text-xl font-bold text-text-main mb-2">Where do the numbers come from?</h3>
      <p className="text-sm text-text-light mb-4">
        <span className={`px-1.5 py-0.5 rounded text-xs ${COLOR_NIVEL.oficial}`}>official</span> data published by a government agency ·{' '}
        <span className={`px-1.5 py-0.5 rounded text-xs ${COLOR_NIVEL.academico}`}>academic</span> study with a published method ·{' '}
        <span className={`px-1.5 py-0.5 rounded text-xs ${COLOR_NIVEL.proxy}`}>proxy</span> data from another fleet (Metrobús CDMX) or our own estimate.
        The solar cost does not include the panel investment.
      </p>
      <table className="min-w-full text-xs divide-y divide-gray-200">
        <thead className="bg-gray-50">
          <tr>
            <th className="px-2 py-2 text-left">Parameter</th>
            <th className="px-2 py-2 text-left">Value</th>
            <th className="px-2 py-2 text-left">Level</th>
            <th className="px-2 py-2 text-left">Source</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {parametros.map(p => (
            <tr key={p.clave}>
              <td className="px-2 py-2 font-mono text-gray-700">{p.clave}</td>
              <td className="px-2 py-2 whitespace-nowrap">{p.valor === null ? '—' : p.valor.toLocaleString('en-US')} {p.unidad}</td>
              <td className="px-2 py-2"><span className={`px-1.5 py-0.5 rounded ${COLOR_NIVEL[p.nivel]}`}>{({ oficial: 'official', academico: 'academic', proxy: 'proxy' } as Record<string, string>)[p.nivel] ?? p.nivel}</span></td>
              <td className="px-2 py-2">
                <a href={p.url} target="_blank" rel="noreferrer" className="text-secondary underline">{p.fuente}</a>
                {p.nota && <div className="text-gray-500 mt-0.5">{p.nota}</div>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </div>
);

const Tarjeta: React.FC<{ titulo: string; subtitulo: string; e: EscenarioImpacto; borde: string; destacado?: boolean }> = ({ titulo, subtitulo, e, borde, destacado }) => (
  <div className={`p-3 bg-white rounded-lg shadow-sm border-l-4 ${borde}`}>
    <h4 className="font-bold text-text-main">{titulo}</h4>
    <p className="text-xs text-text-light mb-2">{subtitulo}</p>
    <dl className="space-y-1 text-sm">
      <div><dt className="text-xs text-text-light">Cost (energy + maintenance)</dt>
        <dd className={`text-lg font-bold ${destacado ? 'text-primary' : 'text-text-main'}`}>{mxn(e.costo_total_mxn)}</dd></div>
      <div><dt className="text-xs text-text-light">CO₂</dt>
        <dd className={`text-lg font-bold ${destacado ? 'text-primary' : 'text-text-main'}`}>{num(e.co2_kg)} kg</dd></div>
      <div className="text-xs text-text-light">
        {e.litros > 0 ? `${num(e.litros)} L of diesel` : `${num(e.kwh)} kWh${e.kwh_solar ? ` (${num(e.kwh_solar)} solar)` : ''}`}
        {' · '}NOx {num(e.nox_g, 0)} g · PM2.5 {num(e.pm25_g, 1)} g
      </div>
    </dl>
  </div>
);

const EnvironmentalImpact: React.FC<EnvironmentalImpactProps> = ({ impacto, parametros }) => {
  const [verFuentes, setVerFuentes] = useState(false);

  if (!impacto) {
    return (
      <div className="p-4 bg-yellow-100 text-yellow-800 rounded-md border border-yellow-300 text-sm">
        Impact is calculated by the NSGA-II engine. Start the backend and optimize again to see it.
      </div>
    );
  }

  const { escenarios: e, ahorro_vs_diesel: ahorro } = impacto;
  const pctSolar = Math.round(impacto.fraccion_solar * 100);

  return (
    <div className="space-y-4">
      {verFuentes && parametros && <ModalFuentes parametros={parametros} onClose={() => setVerFuentes(false)} />}

      <div className="flex justify-between items-center">
        <h3 className="text-lg font-semibold text-text-main">Same operation, three technologies</h3>
        {parametros && (
          <button onClick={() => setVerFuentes(true)} className="flex items-center text-xs text-secondary hover:text-primary">
            <InformationCircleIcon className="h-4 w-4 mr-1" /> Sources
          </button>
        )}
      </div>
      <p className="text-xs text-text-light">{num(impacto.km)} km driven by this solution.</p>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        <Tarjeta titulo="⛽ Current diesel" subtitulo="Pumabús Euro V" e={e.diesel} borde="border-gray-400" />
        <Tarjeta titulo="⚡ Electric" subtitulo={`CFE grid, ${impacto.carga === 'noche' ? 'night' : 'daytime'} charging`} e={e.electrico_red} borde="border-secondary" />
        <Tarjeta titulo="☀️ Electric + solar" subtitulo={`${pctSolar}% charged with solar panels at midday`} e={e.electrico_solar} borde="border-primary" destacado />
      </div>

      <div className="p-3 bg-green-50 rounded-lg border border-green-200 grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
        <div>
          <p className="text-text-light">Grid electric vs. diesel</p>
          <p className="font-bold text-green-700">{num(ahorro.electrico_red.co2_pct, 0)}% less CO₂ · saves {mxn(ahorro.electrico_red.costo_mxn)}</p>
        </div>
        <div>
          <p className="text-text-light">Electric + solar vs. diesel</p>
          <p className="font-bold text-green-700">{num(ahorro.electrico_solar.co2_pct, 0)}% less CO₂ · saves {mxn(ahorro.electrico_solar.costo_mxn)}</p>
        </div>
      </div>
      <p className="text-xs text-gray-500">
        Electric and diesel consumption taken from Metrobús CDMX (proxy); there is no published data for an electric Pumabús. Electric buses have no tailpipe NOx or PM2.5.
      </p>
    </div>
  );
};

export default EnvironmentalImpact;
