import { createRoot } from 'react-dom/client'
import './styles/index.css'
import App from './App.jsx'
import AlertaAnimada from './components/AlertaAnimada.jsx'
import { mostrarAlerta } from './components/alertas.js'
import { aplicarTema, temaGuardado } from './tema.js'

// Aplica el tema guardado (claro u oscuro) antes de mostrar la app.
aplicarTema(temaGuardado())

window.addEventListener('invalid', (evento) => {
  const campo = evento.target;
  if (!(campo instanceof HTMLInputElement || campo instanceof HTMLSelectElement || campo instanceof HTMLTextAreaElement)) return;

  evento.preventDefault();
  campo.focus();
  const etiqueta = campo.labels?.[0]?.textContent?.trim();
  let mensaje = campo.validationMessage;

  if (campo.validity.valueMissing) {
    mensaje = etiqueta ? `Completa el campo ${etiqueta}.` : 'Completa este campo.';
  } else if (campo.validity.typeMismatch) {
    mensaje = etiqueta ? `Ingresa un dato válido en ${etiqueta}.` : 'Ingresa un dato válido.';
  }

  mostrarAlerta(mensaje);
}, true);

createRoot(document.getElementById('root')).render(
  <>
    <App />
    <AlertaAnimada />
  </>
)