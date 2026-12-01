from api.serializers.auth import LoginSerializer, UsuarioSerializer
from api.serializers.inventario import (
    CategoriaSerializer,
    LoteSerializer,
    ProductoQrSerializer,
    ProductoSerializer,
    ProveedorSerializer,
    UbicacionSerializer,
)
from api.serializers.usuarios import RolSerializer, UsuarioAdminSerializer
from api.serializers.bitacora import BitacoraSerializer
from api.serializers.parametros import ParametroSerializer
from api.serializers.cotizaciones import (
    CotizacionSerializer,
    EntradaSerializer,
    EstadoCotizacionSerializer,
    MonedaSerializer,
)
from api.serializers.movimientos import MovimientoSerializer
