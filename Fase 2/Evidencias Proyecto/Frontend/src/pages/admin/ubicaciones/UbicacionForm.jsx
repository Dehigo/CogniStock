import { useState } from 'react';
import { crearUbicacion, editarUbicacion } from '../../../services/api';

function UbicacionForm({ token, ubicacion, onGuardar, onCancelar }) {
  const esNueva = ubicacion === null;
  const [nombre, setNombre] = useState(ubicacion?.nombre ?? '');
  const [descripcion, setDescripcion] = useState(ubicacion?.descripcion ?? '');
  const [error, setError] = useState('');
  const [guardando, setGuardando] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setGuardando(true);

    const datos = { nombre, descripcion };

    try {
      if (esNueva) {
        await crearUbicacion(token, datos);
      } else {
        await editarUbicacion(token, ubicacion.id, datos);
      }
      onGuardar();
    } catch (err) {
      setError(err.message);
    } finally {
      setGuardando(false);
    }
  }

  return (
    <div className="modal-fondo" onClick={onCancelar}>
      <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={handleSubmit}>
        <h3>{esNueva ? 'Nueva ubicación' : `Editar ${ubicacion.nombre}`}</h3>

        <label htmlFor="nombre">Nombre</label>
        <input
          id="nombre"
          value={nombre}
          onChange={(e) => setNombre(e.target.value)}
          maxLength={100}
          placeholder="Ej.: Bodega 1 - Pasillo A - Estante 3"
          required
        />

        <label htmlFor="descripcion">Descripción</label>
        <input id="descripcion" value={descripcion} onChange={(e) => setDescripcion(e.target.value)} maxLength={255} />

        {error && <p className="error">{error}</p>}

        <div className="modal-acciones">
          <button type="button" className="boton boton-secundario" onClick={onCancelar}>
            Cancelar
          </button>
          <button type="submit" className="boton" disabled={guardando}>
            {guardando ? 'Guardando...' : 'Guardar'}
          </button>
        </div>
      </form>
    </div>
  );
}

export default UbicacionForm;
