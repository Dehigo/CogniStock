import { useEffect, useState } from 'react';
import { desactivarUbicacion, editarUbicacion, listarUbicaciones } from '../../../services/api';
import UbicacionForm from './UbicacionForm';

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
        <div className="tarjeta-resumen">
          <span className="tarjeta-resumen-titulo">Total</span>
          <strong className="tarjeta-resumen-numero">{ubicaciones.length}</strong>
          <small className="tarjeta-resumen-subtitulo">ubicaciones creadas</small>
        </div>
        <div className="tarjeta-resumen tarjeta-resumen-azul">
          <span className="tarjeta-resumen-titulo">Activas</span>
          <strong className="tarjeta-resumen-numero">{ubicacionesActivas}</strong>
          <small className="tarjeta-resumen-subtitulo">disponibles para uso</small>
        </div>
        <div className="tarjeta-resumen tarjeta-resumen-gris">
          <span className="tarjeta-resumen-titulo">Inactivas</span>
          <strong className="tarjeta-resumen-numero">{ubicacionesInactivas}</strong>
          <small className="tarjeta-resumen-subtitulo">ocultas temporalmente</small>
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
