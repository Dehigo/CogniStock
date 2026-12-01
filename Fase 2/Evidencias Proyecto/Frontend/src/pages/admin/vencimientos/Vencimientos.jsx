import { useEffect, useState } from 'react';
import { listarLotes } from '../../../services/api';

function formatearFecha(fecha) {
  return fecha ? new Date(`${fecha}T00:00`).toLocaleDateString('es-CL') : 'No vence';
}

// Días que faltan para el vencimiento (negativo = ya venció).
function diasParaVencer(fecha) {
  const hoy = new Date(new Date().toLocaleDateString('en-CA'));
  return Math.round((new Date(fecha) - hoy) / 86400000);
}

function EstadoLote({ fecha }) {
  if (!fecha) return <span className="estado estado-inactivo">Sin vencimiento</span>;
  const dias = diasParaVencer(fecha);
  if (dias < 0) return <span className="estado stock-bajo">Vencido</span>;
  return <span className="estado estado-aprobada">Vence en {dias} día(s)</span>;
}

// Lotes con unidades en bodega: cuándo llegaron, cuándo vencen y dónde están.
function Vencimientos({ token }) {
  const [lotes, setLotes] = useState([]);
  const [estado, setEstado] = useState('por_vencer');
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    listarLotes(token, { estado })
      .then(setLotes)
      .catch((err) => setError(err.message))
      .finally(() => setCargando(false));
  }, [token, estado]);

  return (
    <section>
      <div className="seccion-cabecera">
        <h2>Vencimientos</h2>
      </div>
      <p className="ayuda">
        Cada entrada crea un lote con su fecha de llegada y vencimiento. Las salidas descuentan primero el lote que vence
        antes. Los días de aviso se cambian en Parámetros (DIAS_AVISO_VENCIMIENTO, 15 por defecto).
      </p>

      <div className="filtros">
        <select value={estado} onChange={(e) => setEstado(e.target.value)} aria-label="Lotes a mostrar">
          <option value="por_vencer">Por vencer</option>
          <option value="vencidos">Vencidos</option>
          <option value="">Todos los lotes con stock</option>
        </select>
      </div>

      {error && <p className="error">{error}</p>}

      <div className="tabla-contenedor">
        <table className="tabla">
          <thead>
            <tr>
              <th>Producto</th>
              <th>Ubicación</th>
              <th>Llegada</th>
              <th>Vencimiento</th>
              <th>Unidades</th>
              <th>Estado</th>
            </tr>
          </thead>
          <tbody>
            {cargando && (
              <tr>
                <td colSpan="6" className="tabla-mensaje">Cargando lotes...</td>
              </tr>
            )}

            {!cargando && lotes.length === 0 && (
              <tr>
                <td colSpan="6" className="tabla-mensaje">No hay lotes en esta lista.</td>
              </tr>
            )}

            {!cargando &&
              lotes.map((lote) => (
                <tr key={lote.id}>
                  <td>
                    {lote.producto_codigo} · {lote.producto_nombre}
                  </td>
                  <td>{lote.ubicacion_nombre ?? 'Sin ubicación'}</td>
                  <td className="sin-salto">{formatearFecha(lote.fecha_llegada)}</td>
                  <td className="sin-salto">{formatearFecha(lote.fecha_vencimiento)}</td>
                  <td className="sin-salto">
                    {lote.cantidad_actual} de {lote.cantidad_inicial}
                  </td>
                  <td className="sin-salto">
                    <EstadoLote fecha={lote.fecha_vencimiento} />
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default Vencimientos;
