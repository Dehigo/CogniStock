from django.urls import include, path
from rest_framework.routers import SimpleRouter

from api import views

router = SimpleRouter()
router.register("usuarios", views.UsuarioViewSet, basename="usuario")
router.register("roles", views.RolViewSet, basename="rol")
router.register("categorias", views.CategoriaViewSet, basename="categoria")
router.register("productos", views.ProductoViewSet, basename="producto")
router.register("ubicaciones", views.UbicacionViewSet, basename="ubicacion")
router.register("lotes", views.LoteViewSet, basename="lote")
router.register("proveedores", views.ProveedorViewSet, basename="proveedor")
router.register("bitacora", views.BitacoraViewSet, basename="bitacora")
router.register("parametros", views.ParametroViewSet, basename="parametro")
router.register("monedas", views.MonedaViewSet, basename="moneda")
router.register("estados-cotizacion", views.EstadoCotizacionViewSet, basename="estado-cotizacion")
router.register("cotizaciones", views.CotizacionViewSet, basename="cotizacion")
router.register("entradas", views.EntradaViewSet, basename="entrada")
router.register("movimientos", views.MovimientoViewSet, basename="movimiento")
router.register("recomendaciones", views.RecomendacionViewSet, basename="recomendacion")

urlpatterns = [
    path("health/", views.health_check, name="health-check"),
    path("auth/login/", views.login, name="login"),
    path("auth/logout/", views.logout, name="logout"),
    path("auth/me/", views.usuario_actual, name="usuario-actual"),
    path("productos/qr/", views.producto_por_qr, name="producto-por-qr"),
    path("salidas/", views.registrar_salida, name="registrar-salida"),
    path("agente/consultar/", views.consultar_agente, name="consultar-agente"),
    path("resumen/", views.resumen, name="resumen"),
    path("resumen/negocio/", views.indicadores_negocio, name="indicadores-negocio"),
    path("integraciones/tipo-cambio/", views.tipo_de_cambio, name="tipo-cambio"),
    path("integraciones/feriados/", views.feriados, name="feriados"),
    path("integraciones/producto/", views.buscar_producto, name="buscar-producto"),
    path("", include(router.urls)),
]
