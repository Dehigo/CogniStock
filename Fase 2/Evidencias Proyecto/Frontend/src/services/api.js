const API_URL = import.meta.env.VITE_API_URL ?? '/api';

function mensajeDeError(status, datos) {
  if (status === 429) return 'Demasiados intentos. Espera un minuto e inténtalo de nuevo.';
  if (datos?.detail) return datos.detail;
  if (datos && typeof datos === 'object') return Object.values(datos).flat().join(' ');
  return `Error inesperado (${status}).`;
}

async function pedir(ruta, { token, ...opciones } = {}) {
  let respuesta;
  try {
    respuesta = await fetch(`${API_URL}${ruta}`, {
      ...opciones,
      headers: {
        ...(opciones.body ? { 'Content-Type': 'application/json' } : {}),
        ...(token && { Authorization: `Token ${token}` }),
      },
    });
  } catch {
    throw new Error('No se pudo conectar con el servidor.');
  }

  if (respuesta.status === 204) {
    return null;
  }

  const tipoContenido = respuesta.headers.get('content-type') || '';
  let datos = null;

  if (tipoContenido.includes('application/json')) {
    try {
      datos = await respuesta.json();
    } catch {
      // Si una respuesta correcta llega cortada, es mejor avisar que entregar datos vacíos a la pantalla.
      if (respuesta.ok) throw new Error('La respuesta del servidor llegó incompleta. Intenta de nuevo.');
    }
  } else {
    const texto = await respuesta.text();
    if (texto) {
      datos = { detail: texto.slice(0, 200) };
    }
  }

  if (!respuesta.ok) {
    const error = new Error(mensajeDeError(respuesta.status, datos));
    error.status = respuesta.status; // 401 = la sesión ya no es válida
    throw error;
  }

  return datos;
}

function armarFiltros(filtros) {
  const conValor = Object.entries(filtros).filter(([, valor]) => valor !== '' && valor != null);
  return new URLSearchParams(conValor);
}

export function iniciarSesion(email, password) {
  return pedir('/auth/login/', { method: 'POST', body: JSON.stringify({ email, password }) });
}

export function obtenerUsuario(token) {
  return pedir('/auth/me/', { token });
}

export function cerrarSesion(token) {
  return pedir('/auth/logout/', { method: 'POST', token });
}

export function listarUsuarios(token, filtros = {}) {
  return pedir(`/usuarios/?${armarFiltros(filtros)}`, { token });
}

export function crearUsuario(token, datos) {
  return pedir('/usuarios/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function editarUsuario(token, id, datos) {
  return pedir(`/usuarios/${id}/`, { method: 'PATCH', token, body: JSON.stringify(datos) });
}

export function desactivarUsuario(token, id) {
  return pedir(`/usuarios/${id}/`, { method: 'DELETE', token });
}

export function listarRoles(token) {
  return pedir('/roles/', { token });
}

export function listarCategorias(token, filtros = {}) {
  return pedir(`/categorias/?${armarFiltros(filtros)}`, { token });
}

export function crearCategoria(token, datos) {
  return pedir('/categorias/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function editarCategoria(token, id, datos) {
  return pedir(`/categorias/${id}/`, { method: 'PATCH', token, body: JSON.stringify(datos) });
}

export function desactivarCategoria(token, id) {
  return pedir(`/categorias/${id}/`, { method: 'DELETE', token });
}

export function listarUbicaciones(token, filtros = {}) {
  return pedir(`/ubicaciones/?${armarFiltros(filtros)}`, { token });
}

export function crearUbicacion(token, datos) {
  return pedir('/ubicaciones/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function editarUbicacion(token, id, datos) {
  return pedir(`/ubicaciones/${id}/`, { method: 'PATCH', token, body: JSON.stringify(datos) });
}

export function desactivarUbicacion(token, id) {
  return pedir(`/ubicaciones/${id}/`, { method: 'DELETE', token });
}

export function listarLotes(token, filtros = {}) {
  return pedir(`/lotes/?${armarFiltros(filtros)}`, { token });
}

export function listarProductos(token, filtros = {}) {
  return pedir(`/productos/?${armarFiltros(filtros)}`, { token });
}

export function buscarProductoPorQr(token, codigoQr) {
  return pedir(`/productos/qr/?codigo_qr=${encodeURIComponent(codigoQr)}`, { token });
}

export function registrarSalidaQr(token, datos) {
  return pedir('/salidas/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function crearProducto(token, datos) {
  return pedir('/productos/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function editarProducto(token, id, datos) {
  return pedir(`/productos/${id}/`, { method: 'PATCH', token, body: JSON.stringify(datos) });
}

export function desactivarProducto(token, id) {
  return pedir(`/productos/${id}/`, { method: 'DELETE', token });
}

export function eliminarProducto(token, id) {
  return pedir(`/productos/${id}/eliminar/`, { method: 'DELETE', token });
}

export function listarProveedores(token, filtros = {}) {  return pedir(`/proveedores/?${armarFiltros(filtros)}`, { token });
}

export function crearProveedor(token, datos) {
  return pedir('/proveedores/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function editarProveedor(token, id, datos) {
  return pedir(`/proveedores/${id}/`, { method: 'PATCH', token, body: JSON.stringify(datos) });
}

export function desactivarProveedor(token, id) {
  return pedir(`/proveedores/${id}/`, { method: 'DELETE', token });
}

export function listarBitacora(token, filtros = {}) {
  return pedir(`/bitacora/?${armarFiltros(filtros)}`, { token });
}

export function listarParametros(token) {
  return pedir('/parametros/', { token });
}

export function crearParametro(token, datos) {
  return pedir('/parametros/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function editarParametro(token, id, datos) {
  return pedir(`/parametros/${id}/`, { method: 'PATCH', token, body: JSON.stringify(datos) });
}

export function eliminarParametro(token, id) {
  return pedir(`/parametros/${id}/`, { method: 'DELETE', token });
}

export function listarMonedas(token) {
  return pedir('/monedas/', { token });
}

export function listarCotizaciones(token, filtros = {}) {
  return pedir(`/cotizaciones/?${armarFiltros(filtros)}`, { token });
}

export function crearCotizacion(token, datos) {
  return pedir('/cotizaciones/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function editarCotizacion(token, id, datos) {
  return pedir(`/cotizaciones/${id}/`, { method: 'PATCH', token, body: JSON.stringify(datos) });
}

export function cambiarEstadoCotizacion(token, id, estado, motivo = '') {
  return pedir(`/cotizaciones/${id}/estado/`, { method: 'POST', token, body: JSON.stringify({ estado, motivo }) });
}

export function listarEntradas(token, filtros = {}) {
  return pedir(`/entradas/?${armarFiltros(filtros)}`, { token });
}

export function registrarEntrada(token, datos) {
  return pedir('/entradas/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function listarMovimientos(token, filtros = {}) {
  return pedir(`/movimientos/?${armarFiltros(filtros)}`, { token });
}

export function consultarAgente(token, pregunta) {
  return pedir('/agente/consultar/', { method: 'POST', token, body: JSON.stringify({ pregunta }) });
}

export function listarRecomendaciones(token, filtros = {}) {
  return pedir(`/recomendaciones/?${armarFiltros(filtros)}`, { token });
}

export function revisarRecomendacion(token, id, estado) {
  return pedir(`/recomendaciones/${id}/revisar/`, { method: 'POST', token, body: JSON.stringify({ estado }) });
}

export function obtenerTipoCambio(token, desde, hacia) {
  return pedir(`/integraciones/tipo-cambio/?${armarFiltros({ desde, hacia })}`, { token });
}

export function listarFeriados(token, anio) {
  return pedir(`/integraciones/feriados/?${armarFiltros({ anio })}`, { token });
}

export function obtenerResumen(token) {
  return pedir('/resumen/', { token });
}

export function obtenerIndicadoresNegocio(token) {
  return pedir('/resumen/negocio/', { token });
}

export function crearRecomendacion(token, datos) {
  return pedir('/recomendaciones/', { method: 'POST', token, body: JSON.stringify(datos) });
}

export function buscarProductoExterno(token, codigoBarras) {
  return pedir(`/integraciones/producto/?${armarFiltros({ codigo_barras: codigoBarras })}`, { token });
}
