import { useEffect, useState } from 'react';
import { crearRecomendacion, obtenerIndicadoresNegocio } from '../../../services/api';
import { mostrarAlerta } from '../../../components/alertas';

const PERIODOS = { hoy: 'Hoy', semana: '7 días', mes: '30 días' };
const COMPARADO_CON = { hoy: 'ayer', semana: 'los 7 días anteriores', mes: 'los 30 días anteriores' };
const NOMBRE_MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

const pesos = (valor) => '$' + valor.toLocaleString('es-CL');
const nombreMes = (texto) => NOMBRE_MES[Number(texto.slice(5)) - 1];

// Flecha verde si subió, roja si bajó. Sin datos del período anterior no hay comparación.
function Variacion({ dato, periodo }) {
  if (dato.variacion === null) return <small className="kpi-variacion">sin datos de {COMPARADO_CON[periodo]}</small>;
  const sube = dato.variacion >= 0;
  return (
    <small className="kpi-variacion">
      <span className={sube ? 'kpi-sube' : 'kpi-baja'}>{sube ? '▲' : '▼'} {Math.abs(dato.variacion)}%</span> vs {COMPARADO_CON[periodo]}
    </small>
  );
}

function Kpi({ titulo, valor, children, destacado }) {
  return (
    <div className={`kpi ${destacado ? 'kpi-destacado' : ''}`}>
      <span className="kpi-titulo">{titulo}</span>
      <strong className="kpi-valor">{valor}</strong>
      {children}
    </div>
  );
}

// Gráfico de barras hecho con divs: la altura de cada barra es su porcentaje del valor más alto.
function Barras({ meses, series }) {
  const maximo = Math.max(1, ...meses.flatMap((m) => series.map((s) => m[s.campo])));
  return (
    <div className="grafico">
      <div className="grafico-barras">
        {meses.map((m) => (
          <div key={m.mes} className="grafico-mes">
            <div className="grafico-grupo">
              {series.map((s) => (
                <div
                  key={s.campo}
                  className={`grafico-barra ${s.clase}`}
                  style={{ height: `${(m[s.campo] / maximo) * 100}%` }}
                  data-valor={`${s.nombre}: ${s.formato(m[s.campo])}`}
                />
              ))}
            </div>
            <span className="grafico-etiqueta">{nombreMes(m.mes)}</span>
          </div>
        ))}
      </div>
      {series.length > 1 && (
        <div className="grafico-leyenda">
          {series.map((s) => (
            <span key={s.campo}><i className={s.clase} /> {s.nombre}</span>
          ))}
        </div>
      )}
    </div>
  );
}

// Indicadores para decidir: cuánto se invierte, cuánto sale y qué conviene reponer.
// Solo lectura: todo se calcula en el backend con datos reales (GET /api/resumen/negocio/).
function IndicadoresNegocio({ token }) {
  const [datos, setDatos] = useState(null);
  const [periodo, setPeriodo] = useState('mes');
  const [error, setError] = useState('');
  const [propuestos, setPropuestos] = useState([]);

  useEffect(() => {
    obtenerIndicadoresNegocio(token)
      .then(setDatos)
      .catch((err) => setError(err.message));
  }, [token]);

  if (error) return <p className="error">{error}</p>;
  if (!datos) return <p className="ayuda">Cargando indicadores...</p>;

  // Propone reponer lo que falta para cubrir otro mes de ventas. Una persona la acepta después (como las de la IA).
  async function proponer(p) {
    const cantidad = Math.max(1, p.unidades - p.stock);
    const texto = `¿Proponer reponer ${cantidad} unidades de ${p.nombre}?\nHoy el stock alcanza para ${p.cobertura_dias} días.`;
    if (!window.confirm(texto)) return;
    try {
      await crearRecomendacion(token, {
        producto_codigo: p.codigo,
        cantidad_sugerida: cantidad,
        justificacion: `Desde el dashboard: se vendieron ${p.unidades} en 30 días y el stock (${p.stock}) alcanza para ${p.cobertura_dias} días.`,
      });
      setPropuestos([...propuestos, p.codigo]);
      mostrarAlerta('Propuesta creada. Acéptala o descártala en Asistente IA, en «Propuestas de reposición pendientes».', 'success');
    } catch (err) {
      mostrarAlerta(err.message);
    }
  }

  const actual = datos.periodos[periodo];
  const ultimo = datos.meses[datos.meses.length - 1];

  return (
    <div className="negocio">
      <div className="negocio-cabecera">
        <h3 className="seccion-subtitulo">Indicadores del negocio</h3>
        <p className="solo-imprimir">Reporte CogniStock · {PERIODOS[periodo]} · {new Date().toLocaleString('es-CL')}</p>
        <div className="negocio-acciones">
          <button type="button" className="boton boton-secundario" onClick={() => window.print()}>
            Descargar reporte
          </button>
          <div className="negocio-periodos">
            {Object.entries(PERIODOS).map(([clave, texto]) => (
              <button key={clave} type="button" className={periodo === clave ? 'activo' : ''} onClick={() => setPeriodo(clave)}>
                {texto}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="kpi-grid">
        <Kpi titulo="Inversión en compras" valor={pesos(actual.inversion.actual)} destacado>
          <Variacion dato={actual.inversion} periodo={periodo} />
        </Kpi>
        <Kpi titulo="Unidades vendidas" valor={actual.salidas.actual.toLocaleString('es-CL')}>
          <Variacion dato={actual.salidas} periodo={periodo} />
        </Kpi>
        <Kpi titulo="Valor del inventario" valor={pesos(datos.valor_inventario)}>
          <small className="kpi-variacion">stock actual a precio de compra</small>
        </Kpi>
        <Kpi titulo="Dinero detenido" valor={pesos(datos.valor_detenido)}>
          <small className="kpi-variacion">{datos.stock_detenido.length} productos sin ventas en 30 días</small>
        </Kpi>
      </div>

      <div className="negocio-graficos">
        <div className="negocio-panel">
          <h4>Inversión por mes</h4>
          <p className="ayuda">Este mes: {pesos(ultimo.inversion)}</p>
          <Barras meses={datos.meses} series={[{ campo: 'inversion', nombre: 'Inversión', clase: 'serie-1', formato: pesos }]} />
        </div>
        <div className="negocio-panel">
          <h4>Entradas vs salidas (unidades)</h4>
          <p className="ayuda">Si las salidas siguen a las entradas, lo que se compra se vende.</p>
          <Barras
            meses={datos.meses}
            series={[
              { campo: 'entradas', nombre: 'Entradas', clase: 'serie-1', formato: (v) => v },
              { campo: 'salidas', nombre: 'Salidas', clase: 'serie-2', formato: (v) => v },
            ]}
          />
        </div>
      </div>

      <div className="negocio-graficos">
        <div className="negocio-panel">
          <h4>Más vendidos (30 días)</h4>
          <p className="ayuda">Días de cobertura: cuántos días alcanza el stock al ritmo actual de ventas.</p>
          <div className="tabla-contenedor">
            <table className="tabla">
              <thead>
                <tr><th>Producto</th><th>Vendidas</th><th>Stock</th><th>Cobertura</th><th className="no-imprimir"></th></tr>
              </thead>
              <tbody>
                {datos.mas_vendidos.length === 0 && (
                  <tr><td colSpan="5" className="tabla-mensaje">Sin ventas en los últimos 30 días.</td></tr>
                )}
                {datos.mas_vendidos.map((p) => (
                  <tr key={p.codigo}>
                    <td>{p.nombre}</td>
                    <td>{p.unidades}</td>
                    <td>{p.stock}</td>
                    <td>
                      <span className={`cobertura ${p.cobertura_dias <= 7 ? 'cobertura-urgente' : p.cobertura_dias <= 15 ? 'cobertura-pronto' : 'cobertura-ok'}`}>
                        {p.cobertura_dias <= 7 ? '⚠ ' : ''}{p.cobertura_dias} días
                      </span>
                    </td>
                    <td className="no-imprimir">
                      {p.cobertura_dias <= 15 && (
                        <button type="button" className="boton-reponer" disabled={propuestos.includes(p.codigo)} onClick={() => proponer(p)}>
                          {propuestos.includes(p.codigo) ? '✓ Propuesta' : 'Proponer reposición'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="negocio-panel">
          <h4>Stock sin movimiento (30 días)</h4>
          <p className="ayuda">Dinero inmovilizado: conviene promocionarlo o no volver a comprarlo.</p>
          <div className="tabla-contenedor">
            <table className="tabla">
              <thead>
                <tr><th>Producto</th><th>Stock</th><th>Valor</th></tr>
              </thead>
              <tbody>
                {datos.stock_detenido.length === 0 && (
                  <tr><td colSpan="3" className="tabla-mensaje">✓ Todo el stock tuvo ventas este mes.</td></tr>
                )}
                {datos.stock_detenido.map((p) => (
                  <tr key={p.codigo}>
                    <td>{p.nombre}</td>
                    <td>{p.stock}</td>
                    <td>{pesos(p.valor)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

export default IndicadoresNegocio;
