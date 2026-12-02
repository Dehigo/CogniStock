import { useEffect, useState } from 'react';
import { desactivarUbicacion, editarUbicacion, listarUbicaciones } from '../../../services/api';
import UbicacionForm from './UbicacionForm';

// Íconos simples para las tarjetas de resumen
function Icono({ children }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

const ICONO_TOTAL = (
  <Icono>
    <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" />
    <circle cx="12" cy="10" r="3" />
  </Icono>
);

const ICONO_ACTIVAS = (
  <Icono>
    <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
    <polyline points="22 4 12 14.01 9 11.01" />
  </Icono>
);

const ICONO_INACTIVAS = (
  <Icono>
    <circle cx="12" cy="12" r="10" />
    <line x1="8" y1="12" x2="16" y2="12" />
  </Icono>
);

function Ubicaciones({ token }) {
  const [ubicaciones, setUbicaciones] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');
  const [formulario, setFormulario] = useState(null);

  const ubicacionesActivas = ubicaciones.filter((ubicacion) => ubicacion.activo).length;
  const ubicacionesInactivas = ubicaciones.length - ubicacionesActivas;

  useEffect(() => {
    listarUbicaciones(token)
      .then(setUbicaciones)
      .catch((err) => setError(err.message))
      .finally(() => setCargando(false));
  }, [token]);

  async function cargarUbicaciones() {
    try {
      setUbicaciones(await listarUbicaciones(token));
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }

  async function cambiarEstado(ubicacion) {
    const accion = ubicacion.activo ? 'desactivar' : 'reactivar';
    if (!window.confirm(`¿Seguro que quieres ${accion} la ubicación ${ubicacion.nombre}?`)) return;

    try {
      if (ubicacion.activo) {
        await desactivarUbicacion(token, ubicacion.id);
      } else {
        await editarUbicacion(token, ubicacion.id, { activo: true });
      }
      cargarUbicaciones();
    } catch (err) {
      setError(err.message);
    }
  }

  function alGuardar() {
    setFormulario(null);
    cargarUbicaciones();
  }

  return (
    <section>
      <div className="seccion-cabecera">
        <h2>Ubicaciones</h2>
        <button className="boton" onClick={() => setFormulario({ ubicacion: null })}>
          Nueva ubicación
        </button>
      </div>

      <p className="ayuda">Lugares físicos de la bodega. Cada producto indica en cuál se guarda.</p>

      <div className="resumen-grid">
        <div className="tarjeta-resumen tarjeta-resumen-azul">
          <div className="tarjeta-resumen-header">
            <span className="tarjeta-resumen-icon">{ICONO_TOTAL}</span>
            <span className="tarjeta-resumen-titulo">Total</span>
          </div>
          <div className="tarjeta-resumen-body">
            <strong className="tarjeta-resumen-numero">{ubicaciones.length}</strong>
            <small className="tarjeta-resumen-subtitulo">ubicaciones creadas</small>
          </div>
        </div>
        <div className="tarjeta-resumen tarjeta-resumen-verde">
          <div className="tarjeta-resumen-header">
            <span className="tarjeta-resumen-icon">{ICONO_ACTIVAS}</span>
            <span className="tarjeta-resumen-titulo">Activas</span>
          </div>
          <div className="tarjeta-resumen-body">
            <strong className="tarjeta-resumen-numero">{ubicacionesActivas}</strong>
            <small className="tarjeta-resumen-subtitulo">disponibles para uso</small>
          </div>
        </div>
        <div className="tarjeta-resumen tarjeta-resumen-gris">
          <div className="tarjeta-resumen-header">
            <span className="tarjeta-resumen-icon">{ICONO_INACTIVAS}</span>
            <span className="tarjeta-resumen-titulo">Inactivas</span>
          </div>
          <div className="tarjeta-resumen-body">
            <strong className="tarjeta-resumen-numero">{ubicacionesInactivas}</strong>
            <small className="tarjeta-resumen-subtitulo">ocultas temporalmente</small>
          </div>
        </div>
      </div>

      {error && <p className="error">{error}</p>}

      <div className="tabla-contenedor">
        <table className="tabla">
          <thead>
            <tr>
              <th>Nombre</th>
              <th>Descripción</th>
              <th>Estado</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {cargando && (
              <tr>
                <td colSpan="4" className="tabla-mensaje">Cargando ubicaciones...</td>
              </tr>
            )}

            {!cargando && ubicaciones.length === 0 && (
              <tr>
                <td colSpan="4" className="tabla-mensaje">Todavía no hay ubicaciones.</td>
              </tr>
            )}

            {!cargando &&
              ubicaciones.map((ubicacion) => (
                <tr key={ubicacion.id}>
                  <td>{ubicacion.nombre}</td>
                  <td>{ubicacion.descripcion}</td>
                  <td className="sin-salto">
                    <span className={`estado ${ubicacion.activo ? 'estado-activo' : 'estado-inactivo'}`}>
                      {ubicacion.activo ? 'Activa' : 'Inactiva'}
                    </span>
                  </td>
                  <td className="tabla-acciones">
                    <button className="boton-enlace" onClick={() => setFormulario({ ubicacion })}>
                      Editar
                    </button>
                    <button className="boton-enlace" onClick={() => cambiarEstado(ubicacion)}>
                      {ubicacion.activo ? 'Desactivar' : 'Reactivar'}
                    </button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      {formulario && (
        <UbicacionForm
          token={token}
          ubicacion={formulario.ubicacion}
          onGuardar={alGuardar}
          onCancelar={() => setFormulario(null)}
        />
      )}
    </section>
  );
}

export default Ubicaciones;