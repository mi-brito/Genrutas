import React, { useEffect, useState } from 'react';
import { Bar, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { CapaMapaCU, EscenarioImpacto, Node, Parametro } from '../types';
import {
  DisenoCU, EscenarioCU, PlanDia, cargarEscenarioCU, cargarParametros, disenarRutas, planDia,
} from '../services/cu';
import { ROUTE_COLORS, fetchRouteData } from '../services/mockApi';
import EnvironmentalImpact from './EnvironmentalImpact';
import NumberInput from './NumberInput';

interface PanelCUProps {
  onCapa: (capa: CapaMapaCU | null) => void;
}

type Pestana = 'rutas' | 'dia' | 'modelo';

const hoyLocal = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};
const n = (x: number | null | undefined, d = 0) =>
  x === null || x === undefined ? '—' : x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const mxn = (x: number) => `$${n(x, 0)}`;
// Motor del pronóstico de demanda (variable GENRUTAS_MOTOR del backend).
const NOMBRE_MOTOR: Record<string, string> = {
  sklearn: 'Gradient boosting',
  mindspore: 'Huawei MindSpore neural network',
  ensamble: 'Gradient boosting + Huawei MindSpore',
};
const NOMBRE_PERIODO: Record<string, string> = { clases: 'classes', examenes: 'exams', vacaciones: 'vacation' };

const lineasActuales = (escenario: EscenarioCU, rutas?: number[]) =>
  escenario.rutas
    .filter(r => !rutas || rutas.includes(r.ruta))
    .map(r => ({ id: `actual-${r.ruta}`, color: r.color, trazo: r.trazo, etiqueta: `<b>Current route ${r.ruta}</b><br>${r.longitud_km} km` }));

const PanelCU: React.FC<PanelCUProps> = ({ onCapa }) => {
  const [escenario, setEscenario] = useState<EscenarioCU | null>(null);
  const [parametros, setParametros] = useState<Parametro[] | undefined>();
  const [error, setError] = useState<string | null>(null);
  const [fecha, setFecha] = useState(hoyLocal());
  const [hora, setHora] = useState(15);
  const [base, setBase] = useState('Metro Universidad');
  const [oleada, setOleada] = useState(10);
  const [maxParadas, setMaxParadas] = useState(12);
  const [solarPct, setSolarPct] = useState(100);
  const [kwp, setKwp] = useState(500);
  const [flota, setFlota] = useState(60); // flota real del Pumabús (Memoria UNAM 2024)
  const [cargando, setCargando] = useState<string | null>(null);
  const [plan, setPlan] = useState<PlanDia | null>(null);
  const [diseno, setDiseno] = useState<DisenoCU | null>(null);
  const [pestana, setPestana] = useState<Pestana>('rutas');

  useEffect(() => {
    cargarEscenarioCU()
      .then(e => {
        setEscenario(e);
        onCapa({
          rutasActuales: lineasActuales(e),
          rutasNuevas: [],
          todasParadas: senalesParada(e),
          paraderos: e.paraderos.filter(p => !p.base).map(p => ({
            lat: p.lat, lng: p.lng, nombre: p.nombre, valor: p.peso,
            etiqueta: `Routes ${p.rutas.join(', ')}<br>Weight from nearby enrollment: ${n(p.peso)}`,
          })),
        });
      })
      .catch(e => setError(`Could not load the CU scenario: ${e.message}. Check that the backend is running and the data exists (backend/datos/descargar_datos_cu.py).`));
    cargarParametros().then(setParametros).catch(() => undefined);
    return () => onCapa(null);
  }, []);

  const calcularDia = async () => {
    setCargando('Forecasting the day...');
    setError(null);
    try {
      setPlan(await planDia(fecha, kwp, flota));
      setPestana('dia');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setCargando(null);
    }
  };

  const disenar = async () => {
    if (!escenario) return;
    setCargando(maxParadas === 0 ? 'NSGA-II is designing with all stops (this can take a few minutes)...' : 'NSGA-II is designing the routes (30 to 60 s)...');
    setError(null);
    try {
      const d = await disenarRutas(fecha, hora, base, oleada, solarPct / 100, maxParadas);
      setDiseno(d);
      setPestana('rutas');
      // Trazo por calle de las rutas nuevas (OSRM); si falla, líneas rectas.
      const comoNodo = (p: [number, number]) => ({ id: 0, lat: p[0], lng: p[1], demand: 0, type: 'container' } as Node);
      const nuevas = await Promise.all(d.genrutas.rutas_nsga2.map(async (r, i) => {
        const { geometry } = await fetchRouteData(r.trazo.map(comoNodo));
        return {
          id: `nueva-${r.id}`, color: ROUTE_COLORS[i % ROUTE_COLORS.length], trazo: geometry.length > 1 ? geometry : r.trazo,
          etiqueta: `<b>GenRutas ${r.id}</b><br>${r.paradas.join(' → ')}<br>${r.carga} passengers · ${n(r.distancia_m / 1000, 1)} km`,
        };
      }));
      const directos = d.genrutas.directos.map(v => ({
        id: `directo-${v.paradero}`, color: '#0f172a', trazo: v.trazo,
        etiqueta: `<b>Direct to ${v.nombre}</b><br>${v.viajes} full bus(es) per departure`,
      }));
      onCapa({
        rutasActuales: lineasActuales(escenario, d.actual.rutas.map(r => r.ruta)),
        rutasNuevas: [...nuevas, ...directos],
        todasParadas: senalesParada(escenario),
        paraderos: d.paradas.map(p => ({
          lat: p.lat, lng: p.lng, nombre: p.nombre, valor: p.pasajeros_oleada,
          etiqueta: `${p.pasajeros_oleada} passengers per departure${p.directos ? ` (${p.directos} direct)` : ''}`,
        })),
        base: { lat: d.punto_base[0], lng: d.punto_base[1], nombre: d.base },
      });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setCargando(null);
    }
  };

  const etiqueta = 'block text-xs font-medium text-text-light mb-1';
  const campo = 'w-full border border-gray-300 rounded-md px-2 py-1.5 text-sm';

  return (
    <div className="flex flex-col h-full space-y-4">
      <div>
        <h2 className="text-xl font-bold text-text-main">Pumabús at Ciudad Universitaria</h2>
        <p className="text-xs text-text-light">
          Real routes and stops (OpenStreetMap), AI-forecast demand, and a comparison with current operations.
        </p>
      </div>

      {error && <div className="bg-red-50 border-l-4 border-red-400 text-red-800 p-3 rounded text-sm">{error}</div>}

      <div className="grid grid-cols-2 gap-3">
        <div><label className={etiqueta}>Date</label><input type="date" className={campo} value={fecha} onChange={e => setFecha(e.target.value)} /></div>
        <div>
          <label className={etiqueta}>Hour</label>
          <select className={campo} value={hora} onChange={e => setHora(Number(e.target.value))}>
            {Array.from({ length: 16 }, (_, i) => i + 6).map(h => <option key={h} value={h}>{h}:00 – {h + 1}:00</option>)}
          </select>
        </div>
        <div>
          <label className={etiqueta}>Base</label>
          <select className={campo} value={base} onChange={e => setBase(e.target.value)}>
            {(escenario?.bases ?? ['Metro Universidad']).map(b => <option key={b}>{b}</option>)}
          </select>
        </div>
        <div>
          <label className={etiqueta}>Departures every</label>
          <select className={campo} value={oleada} onChange={e => setOleada(Number(e.target.value))}>
            {[5, 10, 15].map(m => <option key={m} value={m}>{m} min</option>)}
          </select>
        </div>
        <div>
          <label className={etiqueta}>Solar energy: {solarPct}%</label>
          <input type="range" min={0} max={100} step={10} value={solarPct} onChange={e => setSolarPct(Number(e.target.value))} className="w-full" />
        </div>
        <div>
          <label className={etiqueta}>Current stops to use</label>
          <select className={campo} value={maxParadas} onChange={e => setMaxParadas(Number(e.target.value))}>
            <option value={12}>12 busiest (fast)</option>
            <option value={24}>24 busiest</option>
            <option value={0}>All stops of the base (every departure visits all)</option>
          </select>
        </div>
        <div>
          <label className={etiqueta}>Buses in the fleet</label>
          <NumberInput min={1} max={500} step={1} integer className={campo} value={flota} onValueChange={setFlota} />
          <p className="text-[11px] text-gray-500 mt-0.5">Pumabús today: 60 (Memoria UNAM 2024). Affects the full-day plan.</p>
        </div>
        <div><label className={etiqueta}>Solar panels at bases (kWp)</label><NumberInput min={0} step={100} className={campo} value={kwp} onValueChange={setKwp} /></div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <button onClick={calcularDia} disabled={!!cargando || !escenario}
          className="py-2 px-3 border border-primary text-primary rounded-md text-sm font-medium hover:bg-green-50 disabled:opacity-50">
          Day forecast
        </button>
        <button onClick={disenar} disabled={!!cargando || !escenario}
          className="py-2 px-3 bg-primary text-white rounded-md text-sm font-medium hover:bg-green-600 disabled:opacity-50">
          Design routes (NSGA-II)
        </button>
      </div>

      {cargando && (
        <div className="flex items-center text-sm text-text-light">
          <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-primary mr-2" />{cargando}
        </div>
      )}

      <div className="border-b border-gray-200">
        <nav className="-mb-px flex space-x-4 text-sm">
          {([['rutas', 'New routes'], ['dia', 'Full day'], ['modelo', 'Model and sources']] as [Pestana, string][]).map(([clave, texto]) => (
            <button key={clave} onClick={() => setPestana(clave)}
              className={`${pestana === clave ? 'border-primary text-primary' : 'border-transparent text-gray-500 hover:text-gray-700'} py-2 px-1 border-b-2 font-medium`}>
              {texto}
            </button>
          ))}
        </nav>
      </div>

      <div className="flex-grow overflow-y-auto pr-1">
        {pestana === 'rutas' && (diseno ? <ResultadoRutas d={diseno} parametros={parametros} /> : (
          <p className="text-sm text-text-light">Choose a date, hour and base, then click <b>Design routes</b>. On the map, dashed lines are the current Pumabús routes.</p>
        ))}
        {pestana === 'dia' && (plan ? <ResultadoDia p={plan} /> : (
          <p className="text-sm text-text-light">Click <b>Day forecast</b> to see hour-by-hour demand and how GenRutas distributes the trips.</p>
        ))}
        {pestana === 'modelo' && escenario && <Modelo e={escenario} plan={plan} diseno={diseno} />}
      </div>
    </div>
  );
};

// --- Rutas nuevas vs. actuales en una hora ---
const ResultadoRutas: React.FC<{ d: DisenoCU; parametros?: Parametro[] }> = ({ d, parametros }) => {
  const a = d.actual, g = d.genrutas;
  const columnas: [string, EscenarioImpacto, string][] = [
    ['Current · diesel', a.impacto.escenarios.diesel, 'today'],
    ['Current · electric', a.impacto.escenarios.electrico_red, 'CFE grid'],
    ['GenRutas · electric', g.impacto.escenarios.electrico_red, 'CFE grid'],
    ['GenRutas · solar', g.impacto.escenarios.electrico_solar, `${Math.round(g.impacto.fraccion_solar * 100)}% solar`],
  ];
  const co2Hoy = a.impacto.escenarios.diesel.co2_kg;
  const filasServicio: [string, number | null, number | null, number, boolean | null][] = [
    ['Trips per hour', a.recorridos_hora, g.recorridos_hora, 1, null],
    ['km per hour', a.km_hora, g.km_hora, 0, true],
    ['Buses in service', a.unidades, g.unidades, 1, true],
    ['Average wait (min)', a.espera_prom_min, g.espera_prom_min, 1, true],
    ['Passengers per km', a.pasajeros_por_km, g.pasajeros_por_km, 1, false],
    ['kWh per passenger', a.kwh_por_pasajero, g.kwh_por_pasajero, 3, true],
  ];

  return (
    <div className="space-y-4 text-sm">
      <div className="p-3 bg-blue-50 border border-blue-200 rounded-md text-blue-900">
        <b>{n(d.demanda_hora)} passengers</b> from {d.hora}:00 to {d.hora + 1}:00 at the {d.base} base
        {' '}({n(d.pasajeros_oleada)} per departure). Day forecast: {n(d.pasajeros_dia)} trips across the whole Pumabús, {NOMBRE_PERIODO[d.periodo] ?? d.periodo} period.
      </div>

      <div>
        <h3 className="font-semibold text-text-main mb-1">Service in that hour</h3>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-gray-500"><th className="py-1">Indicator</th><th>Current routes</th><th>GenRutas</th></tr></thead>
          <tbody className="divide-y divide-gray-100">
            {filasServicio.map(([nombre, x, y, dec, menorEsMejor]) => {
              const mejor = menorEsMejor !== null && x !== null && y !== null && (menorEsMejor ? y < x : y > x);
              return (
                <tr key={nombre}>
                  <td className="py-1 text-text-light">{nombre}</td>
                  <td>{n(x, dec)}</td>
                  <td className={mejor ? 'font-bold text-green-700' : ''}>{n(y, dec)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div>
        <h3 className="font-semibold text-text-main mb-1">Electrification and solar energy (per hour)</h3>
        <div className="grid grid-cols-2 gap-2">
          {columnas.map(([titulo, e, sub], i) => (
            <div key={titulo} className={`p-2 rounded border ${i === 3 ? 'border-primary bg-green-50' : 'border-gray-200 bg-white'}`}>
              <p className="font-semibold text-text-main text-xs">{titulo} <span className="font-normal text-gray-500">· {sub}</span></p>
              <p className="text-lg font-bold">{n(e.co2_kg, 1)} kg CO₂</p>
              <p className="text-xs text-text-light">{mxn(e.costo_total_mxn)} · {e.litros > 0 ? `${n(e.litros, 0)} L` : `${n(e.kwh, 0)} kWh`}</p>
              {i > 0 && co2Hoy > 0 && <p className="text-xs text-green-700">{n(100 * (1 - e.co2_kg / co2Hoy), 0)}% less CO₂ than today</p>}
            </div>
          ))}
        </div>
      </div>

      <div>
        <h3 className="font-semibold text-text-main mb-1">Routes proposed by GenRutas (every {g.oleada_min} min)</h3>
        <ul className="space-y-1 text-xs">
          {g.directos.map(v => (
            <li key={`d${v.paradero}`} className="p-2 bg-gray-50 rounded"><b>Direct</b> {d.base} ⇄ {v.nombre}: {v.viajes} full bus per departure, {n(v.km, 1)} km</li>
          ))}
          {g.rutas_nsga2.map((r, i) => (
            <li key={r.id} className="p-2 bg-gray-50 rounded flex">
              <span className="w-3 h-3 rounded-full mr-2 mt-0.5 flex-shrink-0" style={{ backgroundColor: ROUTE_COLORS[i % ROUTE_COLORS.length] }} />
              <span>{r.paradas.join(' → ')} · {r.carga} passengers · {n(r.distancia_m / 1000, 1)} km · {Math.round(r.tiempo_s / 60)} min{r.reparada ? ' · split for capacity' : ''}</span>
            </li>
          ))}
        </ul>
        {g.rutas_reparadas > 0 && (
          <p className="text-xs text-gray-500 mt-1">{g.rutas_reparadas} route(s) were split in visiting order because the genetic algorithm left them above 85 passengers.</p>
        )}
      </div>

      <details className="text-xs">
        <summary className="cursor-pointer text-secondary">Detailed impact and sources</summary>
        <div className="mt-2"><EnvironmentalImpact impacto={g.impacto} parametros={parametros} /></div>
      </details>

      <details className="text-xs text-gray-600">
        <summary className="cursor-pointer text-secondary">Assumptions</summary>
        <ul className="list-disc ml-4 mt-1 space-y-1">{d.supuestos.map(s => <li key={s}>{s}</li>)}</ul>
      </details>
    </div>
  );
};

// --- Día completo ---
const ResultadoDia: React.FC<{ p: PlanDia }> = ({ p }) => {
  const datos = p.horas.map(h => ({
    hora: `${h.hora}h`, demanda: h.demanda, actual: h.base.recorridos, genrutas: h.genrutas.recorridos, solar: h.solar_kwh,
  }));
  const b = p.resumen.base, g = p.resumen.genrutas;
  return (
    <div className="space-y-4 text-sm">
      <div className="p-3 bg-blue-50 border border-blue-200 rounded-md text-blue-900">
        <b>{n(p.pasajeros_dia)} trips</b> forecast across the whole Pumabús on {p.fecha} ({NOMBRE_PERIODO[p.periodo]}
        {p.semana_semestre ? `, week ${p.semana_semestre} of the semester` : ''}{p.festivo ? ', public holiday' : ''}).
      </div>
      <div style={{ height: 230 }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={datos} margin={{ top: 5, right: 5, bottom: 5, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="hora" tick={{ fontSize: 10 }} />
            <YAxis yAxisId="izq" tick={{ fontSize: 10 }} />
            <YAxis yAxisId="der" orientation="right" tick={{ fontSize: 10 }} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            <Bar yAxisId="izq" dataKey="demanda" name="Passengers/h" fill="#cbd5e1" />
            <Line yAxisId="der" dataKey="actual" name="Current trips" stroke="#64748b" strokeDasharray="5 4" dot={false} />
            <Line yAxisId="der" dataKey="genrutas" name="GenRutas trips" stroke="#22C55E" strokeWidth={2} dot={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <table className="w-full text-xs">
        <thead><tr className="text-left text-gray-500"><th className="py-1">Whole day</th><th>Current</th><th>GenRutas</th></tr></thead>
        <tbody className="divide-y divide-gray-100">
          <tr><td className="py-1 text-text-light">Trips / km</td><td>{n(b.recorridos)} / {n(b.km)}</td><td>{n(g.recorridos)} / {n(g.km)}</td></tr>
          <tr><td className="py-1 text-text-light">Passengers per trip at peak (vs. capacity)</td><td>{n(b.ocupacion_pico_pct)}%</td><td className="font-bold text-green-700">{n(g.ocupacion_pico_pct)}%</td></tr>
          <tr><td className="py-1 text-text-light">Passengers per trip off-peak</td><td>{n(b.ocupacion_valle_pct)}%</td><td>{n(g.ocupacion_valle_pct)}%</td></tr>
          <tr><td className="py-1 text-text-light">Buses in service at peak</td><td>{n(b.unidades_pico, 1)}</td><td>{n(g.unidades_pico, 1)}</td></tr>
          <tr><td className="py-1 text-text-light">Buses free to charge (9–15 h)</td><td>{n(b.unidades_libres_valle, 1)}</td><td>{n(g.unidades_libres_valle, 1)}</td></tr>
          <tr><td className="py-1 text-text-light">Day energy / solar with {n(p.kwp_solar)} kWp</td><td colSpan={2}>{n(g.kwh)} kWh · {n(g.kwh_solar)} kWh solar ({n(g.fraccion_solar * 100)}%)</td></tr>
          <tr><td className="py-1 text-text-light">Day CO₂: diesel → electric → electric + solar</td>
            <td colSpan={2}>{n(g.impacto.escenarios.diesel.co2_kg / 1000, 2)} → {n(g.impacto.escenarios.electrico_red.co2_kg / 1000, 2)} → <b className="text-green-700">{n(g.impacto.escenarios.electrico_solar.co2_kg / 1000, 2)} t</b></td></tr>
        </tbody>
      </table>
      <p className="text-xs text-gray-500">
        GenRutas does not add trips: it moves off-peak and night trips to the peaks. "Passengers per trip" can exceed 100% because people board and alight along the route.
      </p>
      <details className="text-xs text-gray-600">
        <summary className="cursor-pointer text-secondary">Assumptions</summary>
        <ul className="list-disc ml-4 mt-1 space-y-1">{p.supuestos.map(s => <li key={s}>{s}</li>)}</ul>
      </details>
    </div>
  );
};

// Todos los paraderos actuales (incluidos los de las bases) como señal de parada en el mapa.
const senalesParada = (e: EscenarioCU) => e.paraderos.map(p => ({
  lat: p.lat, lng: p.lng, nombre: p.nombre,
  rutas: p.rutas.length ? `Routes ${p.rutas.join(', ')}` : (p.base ? `${p.base} base` : ''),
}));

// --- Modelo y fuentes ---
const Modelo: React.FC<{ e: EscenarioCU; plan: PlanDia | null; diseno: DisenoCU | null }> = ({ e, diseno }) => {
  const m = e.modelo;
  return (
    <div className="space-y-4 text-sm">
      <div>
        <h3 className="font-semibold text-text-main mb-1">Demand forecast (AI)</h3>
        <p className="text-xs text-text-light mb-2">
          {NOMBRE_MOTOR[m.motor ?? 'sklearn']} trained on real daily ridership at Metro Universidad and Copilco (CDMX open data, up to {e.datos_hasta}),
          the UNAM calendar, public holidays and weather. Validated on {m.dias_prueba} days the model never saw ({m.prueba_desde} to {m.prueba_hasta}).
        </p>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-gray-500"><th className="py-1">Method</th><th>Average error</th></tr></thead>
          <tbody className="divide-y divide-gray-100">
            <tr><td className="py-1 font-semibold">GenRutas ({NOMBRE_MOTOR[m.motor ?? 'sklearn']})</td><td className="font-bold text-green-700">{m.modelo.mape_pct}%</td></tr>
            <tr><td className="py-1">Same day of the previous week</td><td>{m.referencia_semana_anterior.mape_pct}%</td></tr>
            <tr><td className="py-1">Average by day of the week</td><td>{m.referencia_promedio_dia_semana.mape_pct}%</td></tr>
          </tbody>
        </table>
      </div>
      <div className="text-xs text-text-light space-y-1">
        <p><b>Current routes:</b> {e.rutas.length} Pumabús routes traced from OpenStreetMap ({e.rutas.map(r => r.ruta).join(', ')}).</p>
        <p><b>Stops:</b> {e.paraderos.length}, weighted by undergraduate enrollment of nearby faculties (Agenda Estadística UNAM 2025).</p>
        {e.horas_sol_pico && <p><b>Sun at CU:</b> {n(e.horas_sol_pico, 1)} peak sun hours per day (hourly radiation from Open-Meteo/ERA5, last year).</p>}
        {diseno?.motor && <p><b>Engine:</b> {diseno.motor.fuenteMatriz} matrix, {diseno.motor.soluciones_frente} solutions on the Pareto front.</p>}
      </div>
      {diseno?.motor?.graficas?.progreso_optimizacion && (
        <div className="space-y-2">
          <h3 className="font-semibold text-text-main">Genetic algorithm (NSGA-II)</h3>
          <p className="text-xs text-text-light">Convergence over 100 generations and Pareto front from the last "Design routes" run.</p>
          <img src={diseno.motor.graficas.progreso_optimizacion} alt="NSGA-II convergence" className="w-full rounded border" />
          {diseno.motor.graficas.soluciones_finales && <img src={diseno.motor.graficas.soluciones_finales} alt="Pareto front" className="w-full rounded border" />}
        </div>
      )}
      <p className="text-xs text-gray-500">Map data © OpenStreetMap contributors (ODbL).</p>
    </div>
  );
};

export default PanelCU;
