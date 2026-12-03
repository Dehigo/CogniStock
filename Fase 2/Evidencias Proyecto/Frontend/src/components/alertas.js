// Puente para mostrar la alerta animada desde cualquier parte (por ejemplo, la validación de formularios en main.jsx).
let publicarAlerta = null;

export function escucharAlertas(funcion) {
  publicarAlerta = funcion;
}

export function mostrarAlerta(mensaje, tipo = 'error') {
  if (publicarAlerta) publicarAlerta({ mensaje, tipo, clave: Date.now() });
}
