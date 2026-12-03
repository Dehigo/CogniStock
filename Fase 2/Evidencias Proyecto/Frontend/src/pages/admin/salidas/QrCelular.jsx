import QRCode from 'qrcode';
import { useEffect, useState } from 'react';

// En el PC muestra un QR con la dirección de esta pantalla, para registrar la salida desde el celular.
function QrCelular() {
  const url = `${window.location.origin}${window.location.pathname}#salidas`;
  // "localhost" en el celular es el propio celular: ahí el QR no serviría.
  const esLocal = ['localhost', '127.0.0.1'].includes(window.location.hostname);
  const [imagen, setImagen] = useState('');

  useEffect(() => {
    if (!esLocal) QRCode.toDataURL(url, { width: 180, margin: 1 }).then(setImagen);
  }, [url, esLocal]);

  if (esLocal) {
    return (
      <p style={{ margin: '0 0 12px', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
        Para escanear con el celular, abre CogniStock con la dirección de red o del túnel HTTPS (no con localhost) y
        aquí aparecerá un QR para continuar en el teléfono.
      </p>
    );
  }

  return (
    <div style={{ display: 'flex', gap: '16px', alignItems: 'center', flexWrap: 'wrap', marginBottom: '12px' }}>
      {imagen && (
        <img src={imagen} alt="QR para abrir las salidas en el celular" style={{ background: '#fff', borderRadius: '8px', padding: '6px' }} />
      )}
      <div style={{ flex: 1, minWidth: '180px' }}>
        <p style={{ margin: '0 0 6px', fontWeight: 600 }}>¿Estás en el computador?</p>
        <p style={{ margin: '0 0 6px', fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
          Escanea este QR con el celular para abrir Salidas allá y usar su cámara.
        </p>
        <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', wordBreak: 'break-all' }}>{url}</span>
      </div>
    </div>
  );
}

export default QrCelular;
