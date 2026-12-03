import { useState } from 'react';
import { aplicarTema, temaGuardado } from '../tema';

// Botón 🌙 / ☀️ para cambiar entre modo día y modo noche.
function BotonTema() {
  const [tema, setTema] = useState(temaGuardado);
  const esOscuro = tema === 'oscuro';

  function cambiarTema() {
    const nuevo = esOscuro ? 'claro' : 'oscuro';
    aplicarTema(nuevo);
    setTema(nuevo);
  }

  return (
    <button
      type="button"
      className="boton boton-secundario boton-tema"
      onClick={cambiarTema}
      aria-label={esOscuro ? 'Activar modo día' : 'Activar modo noche'}
      title={esOscuro ? 'Modo día' : 'Modo noche'}
    >
      {esOscuro ? '☀️' : '🌙'}
    </button>
  );
}

export default BotonTema;
