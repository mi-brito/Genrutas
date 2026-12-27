import React, { useEffect, useState } from 'react';

// Campo numérico que deja escribir libremente (borrar, teclear varios dígitos, decimales).
// Solo manda el valor al padre cuando es un número válido dentro del rango, y al salir del
// campo corrige lo que quede vacío o fuera de rango.
interface NumberInputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange' | 'min' | 'max'> {
  value: number;
  onValueChange: (value: number) => void;
  min?: number;
  max?: number;
  integer?: boolean;
}

const NumberInput: React.FC<NumberInputProps> = ({ value, onValueChange, min, max, integer, onBlur, ...rest }) => {
  const [texto, setTexto] = useState(String(value));

  // Si el valor cambia desde fuera (cargar escenario, etc.), refleja el nuevo valor.
  useEffect(() => {
    if (Number(texto) !== value) setTexto(String(value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  const ajustar = (x: number) => {
    let v = integer ? Math.round(x) : x;
    if (min !== undefined) v = Math.max(min, v);
    if (max !== undefined) v = Math.min(max, v);
    return v;
  };

  return (
    <input
      {...rest}
      type="number"
      inputMode={integer ? 'numeric' : 'decimal'}
      min={min}
      max={max}
      value={texto}
      onChange={e => {
        const t = e.target.value;
        setTexto(t);
        const x = Number(t);
        if (t.trim() !== '' && Number.isFinite(x) && (min === undefined || x >= min) && (max === undefined || x <= max)) {
          onValueChange(integer ? Math.round(x) : x);
        }
      }}
      onBlur={e => {
        const x = Number(texto);
        const v = texto.trim() === '' || !Number.isFinite(x) ? value : ajustar(x);
        setTexto(String(v));
        if (v !== value) onValueChange(v);
        onBlur?.(e);
      }}
    />
  );
};

export default NumberInput;
