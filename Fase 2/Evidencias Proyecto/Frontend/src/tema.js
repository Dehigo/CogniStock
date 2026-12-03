// Modo noche: el tema se guarda en el navegador y se aplica con data-tema en <html>.
// Los colores de cada tema están en styles/index.css.
export function aplicarTema(tema) {
  document.documentElement.dataset.tema = tema;
  localStorage.setItem('tema', tema);
}

export function temaGuardado() {
  return localStorage.getItem('tema') || 'claro';
}
